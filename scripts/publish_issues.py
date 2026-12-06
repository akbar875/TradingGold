"""Publish reviewed issues to GitHub or GitLab. The default dry run is offline."""

import argparse
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
SEED_IDS = {f"AU-{number:03}" for number in range(1, 34)}
MARKER = re.compile(r"^\[(AU-\d{3})\] ")
PROVIDERS = {"github": ("github.com", "gh"), "gitlab": ("gitlab.com", "glab")}


def detect_repo(remote: str) -> tuple[str, str]:
    match = re.fullmatch(
        r"(?:(?P<scp>git@)|https://|ssh://git@)(github\.com|gitlab\.com)(?(scp):|/)"
        r"([a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+)/?",
        remote,
    )
    if not match:
        raise ValueError("UNSUPPORTED_REMOTE: gunakan origin github.com atau gitlab.com")
    _, host, repo = match.groups()
    repo = repo.removesuffix(".git")
    provider = host.split(".")[0]
    parts = repo.split("/")
    if any(part in {"", ".", ".."} for part in parts) or (provider == "github" and len(parts) != 2):
        raise ValueError("UNSUPPORTED_REMOTE: path proyek tidak valid")
    return provider, repo


def run(args: list[str], *, request: str | None = None) -> str:
    result = subprocess.run(
        args, cwd=ROOT, encoding="utf-8", input=request, capture_output=True, check=False
    )
    if result.returncode:
        # Never echo stderr containing possible auth/URL secrets.
        raise RuntimeError(f"COMMAND_FAILED: {args[0]} {args[1]} (exit {result.returncode})")
    return result.stdout.strip()


def issue_files(directory: Path) -> list[tuple[str, str, Path]]:
    issues = []
    seen = set()
    for path in sorted(directory.glob("AU-*.md")):
        first, _, body = path.read_text(encoding="utf-8").partition("\n")
        match = re.fullmatch(r"# (\[(AU-\d{3})\] .+)", first)
        if not match or not body.strip() or not path.name.startswith(f"{match[2]}-"):
            raise ValueError(f"INVALID_SEED: judul, nama file, atau body invalid: {path.name}")
        if match[2] in seen:
            raise ValueError(f"DUPLICATE_SEED: {match[2]}")
        seen.add(match[2])
        issues.append((match[2], match[1], path))
    if seen != SEED_IDS:
        missing = ", ".join(sorted(SEED_IDS - seen)) or "-"
        extra = ", ".join(sorted(seen - SEED_IDS)) or "-"
        raise ValueError(f"INCOMPLETE_SEEDS: kurang {missing}; tambahan {extra}")
    return issues


def gitlab_issues(repo: str) -> str:
    return f"projects/{quote(repo, safe='')}/issues"


def existing_ids(provider: str, repo: str) -> set[str]:
    if provider == "github":
        pages = json.loads(
            run(
                [
                    "gh",
                    "api",
                    "--paginate",
                    "--slurp",
                    f"repos/{repo}/issues?state=all&per_page=100",
                ]
            )
        )
    else:
        pages = [
            json.loads(
                run(
                    [
                        "glab",
                        "api",
                        "--hostname",
                        "gitlab.com",
                        "--paginate",
                        f"{gitlab_issues(repo)}?scope=all&per_page=100",
                    ]
                )
            )
        ]
    if not isinstance(pages, list) or not pages or any(not isinstance(p, list) for p in pages):
        raise ValueError("INVALID_INVENTORY: halaman issue remote invalid")
    markers: Counter[str] = Counter()
    for page in pages:
        for issue in page:
            if not isinstance(issue, dict) or not isinstance(issue.get("title"), str):
                raise ValueError("INVALID_INVENTORY: judul issue remote invalid")
            if provider == "github" and issue.get("pull_request") is not None:
                continue
            match = MARKER.match(issue["title"])
            if match and match[1] in SEED_IDS:
                markers[match[1]] += 1
    duplicates = sorted(issue_id for issue_id, count in markers.items() if count > 1)
    if duplicates:
        raise ValueError(f"DUPLICATE_REMOTE_SEED: {', '.join(duplicates)}")
    return set(markers)


def create_issue(provider: str, repo: str, title: str, path: Path, labels: list[str]) -> str:
    if provider == "github":
        command = [
            "gh",
            "issue",
            "create",
            "--repo",
            repo,
            "--title",
            title,
            "--body-file",
            str(path),
        ]
        for label in labels:
            command.extend(["--label", label])
        url = run(command)
    else:
        request = {"title": title, "description": path.read_text(encoding="utf-8")}
        if labels:
            request["labels"] = ",".join(labels)
        response = json.loads(
            run(
                [
                    "glab",
                    "api",
                    "--hostname",
                    "gitlab.com",
                    "-X",
                    "POST",
                    gitlab_issues(repo),
                    "--input",
                    "-",
                ],
                request=json.dumps(request),
            )
        )
        url = response.get("web_url") if isinstance(response, dict) else None
    host = PROVIDERS[provider][0]
    issue_path = "issues" if provider == "github" else "-/issues"
    if not isinstance(url, str) or not re.fullmatch(
        rf"https://{re.escape(host)}/{re.escape(repo)}/{issue_path}/[1-9]\d*", url, re.IGNORECASE
    ):
        raise ValueError("INVALID_CREATE_RESPONSE: URL issue tidak dapat diverifikasi")
    return url


def publish_issues(
    provider: str, repo: str, issues: list[tuple[str, str, Path]], labels: list[str]
) -> None:
    existing = existing_ids(provider, repo)
    target = {"provider": provider, "repo": repo}
    counts = {"created": 0, "skipped": 0}
    for issue_id, title, path in issues:
        if issue_id in existing:
            print(f"SKIP {issue_id}: sudah ada")
            counts["skipped"] += 1
            continue
        try:
            url = create_issue(provider, repo, title, path, labels)
        except (OSError, ValueError, RuntimeError):
            print(json.dumps({"status": "INCOMPLETE", **target, **counts, "unconfirmed": issue_id}))
            raise
        print(f"CREATED {issue_id}: {url}")
        counts["created"] += 1
    print(json.dumps({"status": "RECONCILED", **target, **counts}))


def complete_issue(repo: str, issue_id: str, pull_request: int) -> None:
    """Close only an owned seed issue after its explicitly linked PR is merged."""
    login = run(["gh", "api", "user", "--jq", ".login"])
    matches = json.loads(
        run(
            [
                "gh",
                "issue",
                "list",
                "--repo",
                repo,
                "--state",
                "all",
                "--limit",
                "1000",
                "--json",
                "number,title,author,state",
            ]
        )
    )
    matches = [row for row in matches if row["title"].startswith(f"[{issue_id}] ")]
    if len(matches) != 1:
        raise ValueError("Issue harus ditemukan tepat satu kali")
    issue = matches[0]
    if issue["author"]["login"].casefold() != login.casefold():
        raise ValueError("Tidak boleh menutup issue milik orang lain")
    pr = json.loads(run(["gh", "api", f"repos/{repo}/pulls/{pull_request}"]))
    if (
        not pr["merged_at"]
        or pr["base"]["ref"] != "main"
        or pr["base"]["repo"]["full_name"].casefold() != repo.casefold()
        or not re.search(
            rf"(?im)^\s*(?:closes|fixes|resolves|issue:)\s+#{issue['number']}\s*$", pr["body"] or ""
        )
    ):
        raise ValueError("PR harus merged ke main repo ini dan merujuk Issue: #issue")
    if issue["state"] == "CLOSED":
        print(f"SKIP {issue_id}: sudah CLOSED; merged PR #{pull_request} terverifikasi")
        return
    print(
        run(["gh", "issue", "close", str(issue["number"]), "--repo", repo, "--reason", "completed"])
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--publish", action="store_true")
    parser.add_argument("--provider", choices=["auto", *PROVIDERS], default="auto")
    parser.add_argument("--label", action="append", default=[])
    parser.add_argument("--complete", metavar="AU-ID", help="Selesaikan seed issue milik sendiri")
    parser.add_argument("--pull-request", type=int, help="PR merged yang menyelesaikan issue")
    args = parser.parse_args(argv)
    try:
        provider, repo = detect_repo(run(["git", "remote", "get-url", "origin"]))
        if args.provider not in {"auto", provider}:
            raise ValueError(f"PROVIDER_MISMATCH: origin menggunakan {provider}")
        if any(not label.strip() or "," in label for label in args.label):
            raise ValueError("INVALID_LABEL: gunakan satu nama nonkosong per --label")
        issues = issue_files(ROOT / "docs/issues")
        if args.complete is not None:
            if provider != "github" or args.label:
                raise ValueError("INVALID_COMPLETE: completion hanya untuk GitHub tanpa --label")
            if (
                args.complete not in {row[0] for row in issues}
                or not args.pull_request
                or args.pull_request < 1
            ):
                raise ValueError(
                    "INVALID_COMPLETE: --complete membutuhkan ID lokal dan --pull-request positif"
                )
            if not args.publish:
                print(
                    json.dumps(
                        {
                            "status": "DRY_RUN",
                            "provider": provider,
                            "repo": repo,
                            "complete": args.complete,
                            "pull_request": args.pull_request,
                        }
                    )
                )
                return 0
        elif args.pull_request:
            raise ValueError("--pull-request membutuhkan --complete")
        if not args.publish:
            print(
                json.dumps(
                    {
                        "status": "DRY_RUN",
                        "provider": provider,
                        "repo": repo,
                        "count": len(issues),
                        "issues": [x[1] for x in issues],
                        "labels": args.label,
                    },
                    indent=2,
                )
            )
            return 0
        host, cli = PROVIDERS[provider]
        if not shutil.which(cli):
            raise RuntimeError(f"NOT PUBLISHED: {cli} belum tersedia")
        run([cli, "auth", "status", "--hostname", host])
        if args.complete is not None:
            complete_issue(repo, args.complete, args.pull_request)
            return 0
        publish_issues(provider, repo, issues, args.label)
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
