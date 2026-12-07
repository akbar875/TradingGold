"""Build and verify an Aurum source installation archive from a Git commit."""

import argparse
import ast
import hashlib
import io
import json
import re
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = {
    "BACKLOG_ISSUES_AURUM_MT5.md",
    "PRD_AURUM_EXPERT_AI_MT5_V3.md",
    "PROMPT_CODEX_AURUM_EXPERT_AI_MT5_V3.md",
    "README_ID.md",
    "aurum_ai.py",
    "xauusd-trading-demo.html",
}
REQUIRED = BASELINE | {
    ".env.example",
    "CHANGELOG.md",
    "README.md",
    "config/default.yaml",
    "config/signal.schema.json",
    "dashboard/app.py",
    "docs/BASELINE_HASHES.json",
    "docs/INSTALL_WINDOWS_MT5.md",
    "docs/RELEASE_HANDOFF.md",
    "docs/RISK_MANAGEMENT.md",
    "docs/TEST_REPORT.md",
    "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5",
    "mt5/Include/Aurum/Status.mqh",
    "mt5/Presets/Demo_Conservative.set",
    "mt5/Presets/Signal_Only.set",
    "mt5/README_MT5_ID.md",
    "pyproject.toml",
    "python/aurum/__init__.py",
    "python/aurum/cli.py",
    "scripts/compile_mql5.ps1",
    "scripts/release_bundle.py",
    "scripts/setup_windows.ps1",
    "scripts/test_offline.ps1",
    "scripts/test_offline.py",
}
OTHER_ROOT_FILES = {
    ".gitattributes",
    ".gitignore",
    "AGENTS.md",
    "requirements.txt",
    *(f"{directory}/.gitkeep" for directory in ("data", "logs", "models", "reports")),
}
SOURCE_PATH = re.compile(
    r"(?:docs/(?:issues/)?[A-Za-z0-9_-]+\.md"
    r"|python/aurum/[a-z_][a-z0-9_]*\.py"
    r"|scripts/[a-z_][a-z0-9_]*\.(?:py|ps1)"
    r"|mt5/Include/Aurum/[A-Za-z0-9_]+\.mqh"
    r"|tests/test_[a-z0-9_]+\.py"
    r"|tests/fixtures/(?:README\.md|[A-Za-z0-9_]+\.(?:cpp|mq5)))"
)


class BundleError(ValueError):
    """A release input failed its contract."""


def git(*args: str, repo: Path, input_data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", *args], cwd=repo, input=input_data, capture_output=True, check=False
    )
    if result.returncode:
        raise BundleError(f"GIT_INPUT_INVALID: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def source_files(commit: str, repo: Path) -> dict[str, bytes]:
    selected: dict[str, bytes] = {}
    for entry in git("ls-tree", "-r", "-z", commit, repo=repo).split(b"\0"):
        if not entry:
            continue
        metadata, _, raw_path = entry.partition(b"\t")
        path = raw_path.decode("utf-8")
        if path in REQUIRED or path in OTHER_ROOT_FILES or SOURCE_PATH.fullmatch(path):
            mode, kind, object_id = metadata.split()
            if mode not in (b"100644", b"100755") or kind != b"blob":
                raise BundleError(f"UNSAFE_SOURCE: {path}")
            selected[path] = object_id
    if missing := REQUIRED - selected.keys():
        raise BundleError(f"MISSING_SOURCE: {', '.join(sorted(missing))}")
    if len({path.casefold() for path in selected}) != len(selected):
        raise BundleError("UNSAFE_SOURCE: nama file bentrok pada Windows")
    requests = b"".join(object_id + b"\n" for object_id in selected.values())
    blobs = io.BytesIO(git("cat-file", "--batch", repo=repo, input_data=requests))
    files: dict[str, bytes] = {}
    for path, object_id in selected.items():
        header = blobs.readline().split()
        if len(header) != 3 or header[:2] != [object_id, b"blob"] or not header[2].isdigit():
            raise BundleError(f"GIT_INPUT_INVALID: header blob untuk {path}")
        size = int(header[2])
        content = blobs.read(size)
        if len(content) != size or blobs.read(1) != b"\n":
            raise BundleError(f"GIT_INPUT_INVALID: ukuran blob untuk {path}")
        files[path] = content
    if blobs.read(1):
        raise BundleError("GIT_INPUT_INVALID: data blob tambahan")
    return files


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def bundle_bytes(ref: str, repo: Path = ROOT) -> bytes:
    commit = git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}", repo=repo)
    commit_id = commit.decode("ascii").strip()
    files = source_files(commit_id, repo)
    version = tomllib.loads(files["pyproject.toml"].decode())["project"]["version"]
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+rc[1-9]\d*", version):
        raise BundleError("VERSION_INVALID: metadata Python harus memakai versi RC")
    assignments = [
        ast.literal_eval(node.value)
        for node in ast.parse(files["python/aurum/__init__.py"]).body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets
        )
    ]
    ea_versions = re.findall(
        rb'^#property[ \t]+version[ \t]+"([0-9]+\.[0-9]+)"[ \t]*\r?$',
        files["mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5"],
        re.MULTILINE,
    )
    if assignments != [version] or len(ea_versions) != 1:
        raise BundleError("VERSION_INVALID: versi runtime Python atau properti EA tidak cocok")
    digests = {path: sha256(content) for path, content in sorted(files.items())}
    if json.loads(files["docs/BASELINE_HASHES.json"]) != {path: digests[path] for path in BASELINE}:
        raise BundleError("BASELINE_INVALID: SHA-256 baseline tidak cocok")
    manifest = {
        "schema": 1,
        "source_commit": commit_id,
        "python_version": version,
        "ea_property_version": ea_versions[0].decode("ascii"),
        "files": digests,
    }
    files["release-manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    ).encode("ascii")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for path, content in sorted(files.items()):
            info = zipfile.ZipInfo(path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    return output.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("--ref", required=True, help="Commit/tag Git yang akan dikemas")
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        bundle = bundle_bytes(args.ref)
        if args.action == "build":
            output = args.archive.open("xb")
            try:
                with output:
                    output.write(bundle)
            except OSError:
                args.archive.unlink(missing_ok=True)
                raise
        elif args.archive.read_bytes() != bundle:
            raise BundleError("ARCHIVE_MISMATCH: isi atau SHA-256 ZIP berbeda dari commit")
    except (OSError, ValueError, KeyError, SyntaxError) as exc:
        print(f"FAIL | {exc}", file=sys.stderr)
        return 1
    print(f"PASS | {args.action} | SHA-256 {sha256(bundle)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
