import importlib.util
import io
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release_bundle", ROOT / "scripts/release_bundle.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def commit(repo):
    subprocess.run(
        ["git", "-c", "core.autocrlf=false", "add", "--all"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "fixture",
        ],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()


@pytest.fixture
def source(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    files = dict.fromkeys(release.REQUIRED, b"fixture\n")
    files.update(
        {
            "pyproject.toml": b'[project]\nversion = "0.3.0rc1"\n',
            "python/aurum/__init__.py": b'__version__ = "0.3.0rc1"\n',
            "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5": b'#property version "3.00"\n',
            "docs/BASELINE_HASHES.json": json.dumps(
                {name: release.sha256(files[name]) for name in release.BASELINE}
            ).encode(),
            ".env": b"PRIVATE_FIXTURE",
            "data/broker.csv": b"PRIVATE_FIXTURE",
            "logs/private.jsonl": b"PRIVATE_FIXTURE",
            "models/private.joblib": b"PRIVATE_FIXTURE",
            "reports/stale.ex5": b"PRIVATE_FIXTURE",
            "mt5/Experts/stale.ex5": b"PRIVATE_FIXTURE",
        }
    )
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return repo, commit(repo)


def test_bundle_uses_commit_bytes_and_excludes_runtime_data(source):
    repo, revision = source
    first = release.bundle_bytes(revision, repo)
    (repo / "README.md").write_text("working tree", encoding="utf-8")
    subprocess.run(["git", "config", "core.autocrlf", "true"], cwd=repo, check=True)
    assert first == release.bundle_bytes("HEAD", repo)
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert set(archive.namelist()) == release.REQUIRED | {"release-manifest.json"}
        manifest = json.loads(archive.read("release-manifest.json"))
        assert manifest["source_commit"] == revision
        assert manifest["python_version"] == "0.3.0rc1"
        assert manifest["ea_property_version"] == "3.00"
        assert manifest["files"] == {
            name: release.sha256(archive.read(name)) for name in release.REQUIRED
        }
        assert b"PRIVATE_FIXTURE" not in first


@pytest.mark.parametrize(
    ("filename", "replacement", "reason"),
    [
        ("README.md", None, "MISSING_SOURCE"),
        ("python/aurum/__init__.py", b'__version__ = "0.3.0rc2"\n', "VERSION_INVALID"),
        ("pyproject.toml", b'[project]\nversion = "0.3.0.dev0"\n', "VERSION_INVALID"),
        ("README_ID.md", b"changed baseline", "BASELINE_INVALID"),
    ],
)
def test_bad_source_fails_before_writing(
    source, monkeypatch, filename, replacement, reason, capsys
):
    repo, _ = source
    path = repo / filename
    if replacement is None:
        path.unlink()
    else:
        path.write_bytes(replacement)
    revision = commit(repo)
    generate = release.bundle_bytes
    monkeypatch.setattr(release, "bundle_bytes", lambda ref: generate(ref, repo))
    output = repo / "release.zip"
    assert release.main(["build", "--ref", revision, "--archive", str(output)]) == 1
    assert reason in capsys.readouterr().err
    assert not output.exists()


def test_verify_rejects_tampered_archive_and_build_refuses_overwrite(source, monkeypatch, capsys):
    repo, revision = source
    generate = release.bundle_bytes
    monkeypatch.setattr(release, "bundle_bytes", lambda ref: generate(ref, repo))
    output = repo / "release.zip"
    args = ["--ref", revision, "--archive", str(output)]
    assert release.main(["build", *args]) == 0
    assert release.main(["verify", *args]) == 0
    assert release.main(["build", *args]) == 1
    output.write_bytes(output.read_bytes() + b"tampered")
    assert release.main(["verify", *args]) == 1
    assert "ARCHIVE_MISMATCH" in capsys.readouterr().err
