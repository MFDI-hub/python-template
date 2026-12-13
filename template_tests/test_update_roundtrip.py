"""Round-trip the copier update path, the one most likely to break users.

Builds a throwaway two-commit template from this checkout, renders the first
commit, updates that project to the second, and asserts the update is
conflict-free and does not re-run the copy-only git tasks.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

_GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "template-test",
    "GIT_AUTHOR_EMAIL": "template-test@example.com",
    "GIT_COMMITTER_NAME": "template-test",
    "GIT_COMMITTER_EMAIL": "template-test@example.com",
}

_COPY_DATA = (
    "-d",
    "package_name=demo-pkg",
    "-d",
    "package_module=demo_pkg",
    "-d",
    "package_description=Update round-trip.",
    "-d",
    "package_author_name=Demo Author",
    "-d",
    "package_author_email=demo@example.com",
    "-d",
    "package_github_org=demo-org",
)


def _git(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, text=True, capture_output=True, check=False, env=_GIT_ENV
    )
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, result.args, result.stdout, result.stderr
        )
    return result.stdout.strip()


def _copier(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "copier", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        env=_GIT_ENV,
    )


def _build_template_repo(tmp_path: Path) -> tuple[Path, str, str]:
    """Create a two-commit template repo and return it with both commits."""
    repo = tmp_path / "template-src"
    repo.mkdir()
    shutil.copy(ROOT / "copier.yml", repo / "copier.yml")
    shutil.copytree(ROOT / "template", repo / "template")
    _git("init", "--quiet", cwd=repo)
    _git("add", "-A", cwd=repo)
    _git("commit", "--quiet", "-m", "initial template", cwd=repo)
    first = _git("rev-parse", "HEAD", cwd=repo)

    # README.md is in _skip_if_exists, so update would leave it alone.
    doc = repo / "template" / "docs" / "development.md.jinja"
    doc.write_text(
        doc.read_text(encoding="utf-8") + "\nUpdated by the round-trip test.\n",
        encoding="utf-8",
    )
    _git("add", "-A", cwd=repo)
    _git("commit", "--quiet", "-m", "template update", cwd=repo)
    second = _git("rev-parse", "HEAD", cwd=repo)
    return repo, first, second


@pytest.mark.integration
def test_copier_update_is_conflict_free(tmp_path: Path) -> None:
    repo, first, second = _build_template_repo(tmp_path)

    project = tmp_path / "project"
    copy = _copier(
        "copy",
        "--defaults",
        "--trust",
        "--quiet",
        "--vcs-ref",
        first,
        *_COPY_DATA,
        str(repo),
        str(project),
        cwd=tmp_path,
    )
    assert copy.returncode == 0, copy.stdout + copy.stderr

    commits_before = int(_git("rev-list", "--count", "HEAD", cwd=project))
    update = _copier("update", "--defaults", "--trust", "--quiet", "--vcs-ref", second, cwd=project)
    assert update.returncode == 0, update.stdout + update.stderr

    # The git tasks have `when: _copier_operation == 'copy'`; an update must not
    # commit the user's staged work (or conflict markers).
    commits_after = int(_git("rev-list", "--count", "HEAD", cwd=project))
    assert commits_after == commits_before, "copier update reran the copy-only git tasks"

    doc = (project / "docs" / "development.md").read_text(encoding="utf-8")
    assert "Updated by the round-trip test." in doc, "update did not apply the template change"

    for path in project.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "<<<<<<<" not in text, f"conflict markers left in {path}"
        assert ">>>>>>>" not in text, f"conflict markers left in {path}"
