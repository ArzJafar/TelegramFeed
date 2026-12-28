"""Regression tests for operational CLI scripts (no Docker daemon required)."""

from __future__ import annotations

import io
import os
import subprocess
import tarfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI = REPO_ROOT / "telegramfeed"
SETUP = REPO_ROOT / "setup.sh"


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("COMPOSE_PROJECT_NAME", None)
    return env


@pytest.mark.parametrize("script", [CLI, SETUP])
def test_shell_scripts_have_valid_syntax(script: Path):
    result = subprocess.run(["bash", "-n", str(script)], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_normalize_archive_entry_handles_legacy_prefix_and_traversal():
    result = subprocess.run(
        ["bash", "-c", 'source "$1"\nnormalize_archive_entry "./db.dump"\nnormalize_archive_entry "session.tgz"', "_", str(CLI)],
        cwd=REPO_ROOT,
        env=_clean_env(),
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["db.dump", "session.tgz"]

    for bad in ("../etc/passwd", "a/../../b", "/abs/path", "a//b", "a/./b", "./", ""):
        result = subprocess.run(
            ["bash", "-c", 'source "$1"; normalize_archive_entry "$2" >/dev/null', "_", str(CLI), bad],
            cwd=REPO_ROOT,
            env=_clean_env(),
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0, bad


def _make_tar(path: Path, entries: list[tuple[str, str]]) -> None:
    """Create a .tgz at path. entries are (name, kind) where kind is file/dir/symlink."""
    with tarfile.open(path, "w:gz") as tf:
        for name, kind in entries:
            info = tarfile.TarInfo(name)
            if kind == "dir":
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                tf.addfile(info)
            elif kind == "symlink":
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                info.mode = 0o777
                tf.addfile(info)
            else:
                payload = b"data"
                info.size = len(payload)
                info.mode = 0o644
                tf.addfile(info, io.BytesIO(payload))


def _validate_nested(archive: Path, prefix: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", 'source "$1"; validate_nested_tar "$2" "$3"', "_", str(CLI), str(archive), prefix],
        cwd=REPO_ROOT,
        env=_clean_env(),
        text=True,
        capture_output=True,
        check=False,
    )


def test_validate_nested_tar_accepts_safe_archive(tmp_path):
    archive = tmp_path / "media.tgz"
    _make_tar(
        archive,
        [("media", "dir"), ("media/", "dir"), ("media/file.bin", "file")],
    )
    result = _validate_nested(archive, "media")
    assert result.returncode == 0, result.stderr


def test_validate_nested_tar_rejects_missing_prefix_and_traversal(tmp_path):
    missing = tmp_path / "missing.tgz"
    _make_tar(missing, [("other", "dir"), ("other/file.bin", "file")])
    assert _validate_nested(missing, "media").returncode != 0

    traversal = tmp_path / "traversal.tgz"
    _make_tar(traversal, [("media/", "dir"), ("media/../evil", "file")])
    assert _validate_nested(traversal, "media").returncode != 0

    symlink = tmp_path / "symlink.tgz"
    _make_tar(symlink, [("media/", "dir"), ("media/link", "symlink")])
    assert _validate_nested(symlink, "media").returncode != 0


def test_setup_generates_production_environment():
    text = SETUP.read_text(encoding="utf-8")
    assert "ENVIRONMENT=production" in text
    assert "ENVIRONMENT=development" not in text
