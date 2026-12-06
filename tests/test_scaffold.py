import importlib.util
import json
import shutil
from hashlib import sha256
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("publisher", ROOT / "scripts/publish_issues.py")
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


def test_baseline_files_match_original_sha256():
    manifest = json.loads((ROOT / "docs/BASELINE_HASHES.json").read_text(encoding="utf-8"))
    assert set(manifest) == {
        "BACKLOG_ISSUES_AURUM_MT5.md",
        "PRD_AURUM_EXPERT_AI_MT5_V3.md",
        "PROMPT_CODEX_AURUM_EXPERT_AI_MT5_V3.md",
        "README_ID.md",
        "aurum_ai.py",
        "xauusd-trading-demo.html",
    }
    for filename, expected in manifest.items():
        assert sha256((ROOT / filename).read_bytes()).hexdigest() == expected, filename


def test_all_seed_issues_have_unique_ids_and_acceptance():
    issues = publisher.issue_files(ROOT / "docs/issues")
    assert {row[0] for row in issues} == {f"AU-{n:03}" for n in range(1, 34)}
    for _, _, path in issues:
        text = path.read_text(encoding="utf-8")
        for required in ("Acceptance criteria", "Skenario tes", "Dependencies", "Status:"):
            assert required in text


@pytest.mark.parametrize(
    ("remote", "expected"),
    [
        ("https://github.com/akbar875/TradingGold.git", ("github", "akbar875/TradingGold")),
        ("git@github.com:akbar875/TradingGold.git", ("github", "akbar875/TradingGold")),
        ("https://gitlab.com/group/sub/Aurum.git", ("gitlab", "group/sub/Aurum")),
        ("git@gitlab.com:group/sub/Aurum.git", ("gitlab", "group/sub/Aurum")),
        ("ssh://git@gitlab.com/group/sub/Aurum", ("gitlab", "group/sub/Aurum")),
    ],
)
def test_remote_detection(remote, expected):
    assert publisher.detect_repo(remote) == expected


@pytest.mark.parametrize("provider", ["github", "gitlab"])
def test_dry_run_never_calls_provider_cli(monkeypatch, capsys, provider):
    calls = []

    def run(args):
        calls.append(args)
        assert args[0] == "git"
        return f"https://{provider}.com/akbar875/TradingGold.git"

    monkeypatch.setattr(publisher, "run", run)
    assert publisher.main([]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "DRY_RUN"
    assert report["provider"] == provider
    assert report["count"] == 33
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("problem", "reason"),
    [
        ("empty", "INVALID_SEED"),
        ("missing", "INCOMPLETE_SEEDS"),
        ("duplicate", "DUPLICATE_SEED"),
        ("unreviewed", "INCOMPLETE_SEEDS"),
    ],
)
def test_bad_seed_cannot_reach_publish(monkeypatch, tmp_path, capsys, problem, reason):
    directory = tmp_path / "docs/issues"
    shutil.copytree(ROOT / "docs/issues", directory)
    seed = next(directory.glob("AU-001-*.md"))
    if problem == "empty":
        seed.write_text("", encoding="utf-8")
    elif problem == "missing":
        seed.unlink()
    elif problem == "duplicate":
        shutil.copyfile(seed, directory / "AU-001-duplicate.md")
    else:
        (directory / "AU-034-extra.md").write_text("# [AU-034] Extra\nBody", encoding="utf-8")

    def run(args):
        assert args[0] == "git"
        return "https://github.com/akbar875/TradingGold.git"

    monkeypatch.setattr(publisher, "ROOT", tmp_path)
    monkeypatch.setattr(publisher, "run", run)
    assert publisher.main(["--publish"]) == 1
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize(
    ("remote", "options", "reason"),
    [
        ("https://example.com/a/b", [], "UNSUPPORTED_REMOTE"),
        ("https://github.com/a/../b", [], "UNSUPPORTED_REMOTE"),
        ("https://github.com:a/b", [], "UNSUPPORTED_REMOTE"),
        ("https://gitlab.com/a/b", ["--provider", "github"], "PROVIDER_MISMATCH"),
        ("https://gitlab.com/a/b", ["--complete", "AU-031"], "INVALID_COMPLETE"),
        ("https://github.com/a/b", ["--complete", ""], "INVALID_COMPLETE"),
        ("https://github.com/a/b", ["--label", "a,b"], "INVALID_LABEL"),
    ],
)
def test_invalid_publisher_options_fail_before_auth(monkeypatch, capsys, remote, options, reason):
    def run(args):
        assert args[0] == "git"
        return remote

    monkeypatch.setattr(publisher, "run", run)
    assert publisher.main(["--publish", *options]) == 1
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize("provider", ["github", "gitlab"])
def test_rerun_after_partial_publish(monkeypatch, capsys, provider):
    calls = []
    issues = [{"title": "[AU-001] existing", "state": "closed"}]
    cli = {"github": "gh", "gitlab": "glab"}[provider]
    repo = "owner/project" if provider == "github" else "owner/subgroup/project"
    remote = f"https://{provider}.com/{repo}"

    def run(args, *, request=None):
        calls.append(args)
        if args[0] == "git":
            return remote
        assert args[0] == cli
        if args[1] == "auth":
            assert args[2:] == ["status", "--hostname", f"{provider}.com"]
            return ""
        if "--paginate" in args:
            if provider == "github":
                assert "--slurp" in args
                assert args[-1] == f"repos/{repo}/issues?state=all&per_page=100"
                pr = {"title": "[AU-003] PR, not an issue", "pull_request": {}}
                return json.dumps([[pr], issues])
            assert args[-1] == "projects/owner%2Fsubgroup%2Fproject/issues?scope=all&per_page=100"
            return json.dumps(issues)
        if provider == "github":
            assert args[:3] == ["gh", "issue", "create"]
            assert args[-2:] == ["--label", "type:feature"]
            path = Path(args[args.index("--body-file") + 1])
            title = args[args.index("--title") + 1]
            assert path.read_text(encoding="utf-8").startswith(f"# {title}")
        else:
            assert args[-5:] == [
                "-X",
                "POST",
                "projects/owner%2Fsubgroup%2Fproject/issues",
                "--input",
                "-",
            ]
            payload = json.loads(request)
            assert payload["labels"] == "type:feature"
            title = payload["title"]
            path = next((ROOT / "docs/issues").glob(f"{title[1:7]}-*.md"))
            assert payload["description"] == path.read_text(encoding="utf-8")
        assert all(row["title"] != title for row in issues)
        issues.append({"title": title, "state": "opened"})
        if title.startswith("[AU-003]"):
            raise RuntimeError("COMMAND_FAILED: response lost")
        namespace = "issues" if provider == "github" else "-/issues"
        url = f"{remote}/{namespace}/{len(issues)}"
        return url if provider == "github" else json.dumps({"web_url": url})

    monkeypatch.setattr(publisher, "run", run)
    monkeypatch.setattr(publisher.shutil, "which", lambda name: cli if name == cli else None)
    args = ["--publish", "--provider", provider, "--label", "type:feature"]
    assert publisher.main(args) == 1
    partial = json.loads(capsys.readouterr().out.splitlines()[-2])
    assert (partial["status"], partial["created"], partial["skipped"]) == ("INCOMPLETE", 1, 1)
    assert partial["unconfirmed"] == "AU-003"
    assert publisher.main(args) == 0
    report = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (report["status"], report["created"], report["skipped"]) == ("RECONCILED", 30, 3)
    assert publisher.main(args) == 0
    report = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (report["status"], report["created"], report["skipped"]) == ("RECONCILED", 0, 33)
    assert len(issues) == 33


@pytest.mark.parametrize(
    ("inventory", "reason"),
    [
        ("{}", "INVALID_INVENTORY"),
        ('[[{"title": "[AU-001] A"}], [{"title": "[AU-001] B"}]]', "DUPLICATE_REMOTE_SEED"),
    ],
)
def test_bad_inventory_never_creates_issues(monkeypatch, capsys, inventory, reason):
    def run(args):
        if args[0] == "git":
            return "https://github.com/owner/project"
        if args[1] == "auth":
            return ""
        assert args[1] == "api"
        return inventory

    monkeypatch.setattr(publisher, "run", run)
    monkeypatch.setattr(publisher.shutil, "which", lambda _: "gh")
    assert publisher.main(["--publish"]) == 1
    assert reason in capsys.readouterr().out


def test_unconfirmed_create_response_is_not_counted(monkeypatch, capsys):
    def run(args):
        if args[0] == "git":
            return "https://github.com/owner/project"
        return "[[]]" if "--paginate" in args else ""

    monkeypatch.setattr(publisher, "run", run)
    monkeypatch.setattr(publisher.shutil, "which", lambda _: "gh")
    assert publisher.main(["--publish"]) == 1
    progress, error = capsys.readouterr().out.splitlines()
    assert json.loads(progress)["created"] == 0
    assert "INVALID_CREATE_RESPONSE" in error


def test_json_schema_itself_is_valid():
    schema = json.loads((ROOT / "config/signal.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)


def test_completion_dry_run_never_contacts_github(monkeypatch, capsys):
    def run(args):
        assert args[0] == "git"
        return "https://github.com/akbar875/TradingGold.git"

    monkeypatch.setattr(publisher, "run", run)
    assert publisher.main(["--complete", "AU-004", "--pull-request", "36"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "DRY_RUN"


@pytest.mark.parametrize("failure", [None, "other-owner", "unmerged", "other-base", "unlinked"])
def test_completion_requires_owned_issue_and_merged_linked_pr(monkeypatch, failure):
    calls = []

    def run(args):
        calls.append(args)
        if args[:3] == ["gh", "api", "user"]:
            return "owner"
        if args[:3] == ["gh", "issue", "list"]:
            return json.dumps(
                [
                    {
                        "number": 4,
                        "title": "[AU-004] Compile",
                        "state": "OPEN",
                        "author": {"login": "other" if failure == "other-owner" else "owner"},
                    }
                ]
            )
        if args[:2] == ["gh", "api"]:
            return json.dumps(
                {
                    "merged_at": None if failure == "unmerged" else "2026-11-23T00:00:00Z",
                    "base": {
                        "ref": "dev" if failure == "other-base" else "main",
                        "repo": {"full_name": "owner/repo"},
                    },
                    "body": "Closes #5" if failure == "unlinked" else "Closes #4",
                }
            )
        assert args[:3] == ["gh", "issue", "close"]
        return "closed"

    monkeypatch.setattr(publisher, "run", run)
    if failure:
        with pytest.raises(ValueError):
            publisher.complete_issue("owner/repo", "AU-004", 36)
        assert not any(args[:3] == ["gh", "issue", "close"] for args in calls)
    else:
        publisher.complete_issue("owner/repo", "AU-004", 36)
        assert calls[-1][:4] == ["gh", "issue", "close", "4"]
