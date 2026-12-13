"""Failure-path tests for repo_check checkers.

The happy path is covered once by test_repo_check_renders_and_verifies.
These cases mutate a rendered project so each guard raises CheckFailed, which
keeps the repo's own 80% coverage gate meaningful.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import repo_check
from repo_check import Answers, CheckFailed

if TYPE_CHECKING:
    from collections.abc import Iterator

ANSWER = Answers("dash-name", "demo-pkg", "demo_pkg")


@pytest.fixture(scope="session")
def rendered(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("rendered")
    assert repo_check.main(["--keep", str(root)]) == 0
    return root / "dash-name"


@pytest.fixture
def project(rendered: Path, tmp_path: Path) -> Iterator[Path]:
    dest = tmp_path / "project"
    shutil.copytree(rendered, dest)
    yield dest


def _mutate(dest: Path, rel: str, old: str, new: str) -> None:
    path = dest / rel
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{rel}: expected {old!r}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


CASES = [
    pytest.param(
        ("Makefile", None, None, repo_check.check_files_exist, "missing generated files"),
        id="missing-file",
    ),
    pytest.param(
        ("README.md", None, None, repo_check.check_no_jinja_leftovers, "unrendered Jinja"),
        id="jinja-leftover",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'license = "MIT"',
            'license = "Apache-2.0"',
            repo_check.check_pyproject,
            "license",
        ),
        id="license",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'requires-python = ">=3.11"',
            'requires-python = ">=3.12"',
            repo_check.check_pyproject,
            "requires-python",
        ),
        id="requires-python",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'dynamic = ["version"]',
            "dynamic = []",
            repo_check.check_pyproject,
            "project.dynamic",
        ),
        id="dynamic",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'demo_pkg = "demo_pkg.demo_pkg:main"',
            'demo_pkg = "demo_pkg.other:main"',
            repo_check.check_pyproject,
            "console script",
        ),
        id="console-script",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "codespell>=2.4.3",\n',
            "",
            repo_check.check_pyproject,
            "missing codespell",
        ),
        id="dev-group-missing-tool",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "S",       # flake8-bandit (security) — remove if it gets in the way\n',
            "",
            repo_check.check_pyproject,
            "bandit",
        ),
        id="ruff-S",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "TC",      # flake8-type-checking (move type-only imports behind TYPE_CHECKING)\n',
            "",
            repo_check.check_pyproject,
            "TC",
        ),
        id="ruff-TC",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "TC",      # flake8-type-checking (move type-only imports behind TYPE_CHECKING)\n',
            '    "TCH",\n    "TC",      # flake8-type-checking (move type-only imports behind TYPE_CHECKING)\n',
            repo_check.check_pyproject,
            "TCH",
        ),
        id="ruff-TCH",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "D",       # pydocstyle (Google-style docstrings; see [tool.ruff.lint.pydocstyle])\n',
            "",
            repo_check.check_pyproject,
            "pydocstyle",
        ),
        id="ruff-D",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'convention = "google"',
            'convention = "numpy"',
            repo_check.check_pyproject,
            "convention",
        ),
        id="pydocstyle-convention",
    ),
    pytest.param(
        (
            "pyproject.toml",
            "fail_under = 80",
            "fail_under = 90",
            repo_check.check_pyproject,
            "fail_under",
        ),
        id="coverage-gate",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '[tool.commitizen]\nname = "cz_conventional_commits"',
            '[tool.commitizen]\nname = "cz_conventional_commits"\nupdate_changelog_on_bump = true',
            repo_check.check_pyproject,
            "update_changelog_on_bump",
        ),
        id="commitizen-changelog",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '[tool.commitizen]\nname = "cz_conventional_commits"',
            '[tool.commitizen]\nname = "cz_conventional_commits"\ntag_format = "v$version"',
            repo_check.check_pyproject,
            "tag_format",
        ),
        id="commitizen-tag",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '# being explicit keeps editors and CI on the same target.\npython-version = "3.11"',
            '# being explicit keeps editors and CI on the same target.\npython-version = "3.12"',
            repo_check.check_pyproject,
            "python-version",
        ),
        id="ty-python",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'testpaths = ["tests"]',
            'testpaths = ["test"]',
            repo_check.check_pyproject,
            "testpaths",
        ),
        id="pytest-testpaths",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'python_files = ["test_*.py", "*_test.py"]',
            'python_files = ["*.py"]',
            repo_check.check_pyproject,
            "python_files",
        ),
        id="pytest-python-files",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'testpaths = ["tests"]',
            'testpaths = ["tests"]\npythonpath = ["src"]',
            repo_check.check_pyproject,
            "pythonpath",
        ),
        id="pytest-pythonpath",
    ),
    pytest.param(
        (
            "pyproject.toml",
            "property-testing = [",
            "property-testing-extra = [",
            repo_check.check_pyproject,
            "property-testing",
        ),
        id="missing-group",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'default-groups = ["dev", "docs"]',
            'default-groups = ["dev"]',
            repo_check.check_pyproject,
            "default-groups",
        ),
        id="uv-default-groups",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'cache-keys = [{ file = "pyproject.toml" }, { git = { commit = true, tags = true } }]',
            'cache-keys = [{ file = "pyproject.toml" }]',
            repo_check.check_pyproject,
            "cache-keys",
        ),
        id="uv-cache-keys",
    ),
    pytest.param(
        ("pyproject.toml", "[tool.deptry]", "[tool.deptry2]", repo_check.check_pyproject, "deptry"),
        id="deptry-missing",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '    "ruff",\n    "ty",',
            '    "ty",',
            repo_check.check_pyproject,
            "DEP002",
        ),
        id="deptry-dep002",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'default-groups = ["dev", "docs"]',
            'default-groups = ["dev", "docs"]\nscripts = { foo = "bar" }',
            repo_check.check_pyproject,
            "uv.scripts",
        ),
        id="uv-scripts",
    ),
    pytest.param(
        (
            "pyproject.toml",
            '"uv-dynamic-versioning[hatch]>=0.14.1"',
            '"hatchling"',
            repo_check.check_pyproject,
            "uv-dynamic-versioning",
        ),
        id="build-uv-dynamic",
    ),
    pytest.param(
        (
            "pyproject.toml",
            'fallback-version = "0.0.0"',
            'fallback-version = "1.0.0"',
            repo_check.check_pyproject,
            "fallback-version",
        ),
        id="fallback-version",
    ),
    pytest.param(
        (
            "pyproject.toml",
            "https://demo-org.github.io/demo-pkg/",
            "https://example.com",
            repo_check.check_pyproject,
            "Documentation URL",
        ),
        id="docs-url",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "matrix.os",
            "matrix.os-removed",
            repo_check.check_workflows,
            "matrix.os",
        ),
        id="ci-matrix-os",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "uv run python devtools/lint.py --check",
            "uv run python devtools/lint.py",
            repo_check.check_workflows,
            "--check",
        ),
        id="ci-lint-check",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "uv audit --locked",
            "uv audit",
            repo_check.check_workflows,
            "audit --locked",
        ),
        id="ci-audit",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "run: uv sync --locked",
            "run: pip-audit && uv sync --locked",
            repo_check.check_workflows,
            "must audit with uv audit",
        ),
        id="ci-pip-audit",
    ),
    pytest.param(
        (".github/workflows/ci.yml", '"3.15"', '"3.16"', repo_check.check_workflows, "3.15"),
        id="ci-python-315",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "  cancel-in-progress: true\n",
            "",
            repo_check.check_workflows,
            "cancel",
        ),
        id="ci-cancel",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "timeout-minutes: 20",
            "",
            repo_check.check_workflows,
            "timeout",
        ),
        id="ci-timeout",
    ),
    pytest.param(
        (
            ".github/workflows/ci.yml",
            "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
            "actions/checkout@v7",
            repo_check.check_workflows,
            "pin actions",
        ),
        id="ci-pinned-actions",
    ),
    pytest.param(
        (
            ".github/workflows/publish.yml",
            "Smoke-test the wheel",
            "Test the wheel",
            repo_check.check_workflows,
            "import the built wheel",
        ),
        id="publish-smoke",
    ),
    pytest.param(
        (
            ".github/workflows/publish.yml",
            "uv build --no-sources",
            "uv build",
            repo_check.check_workflows,
            "no-sources",
        ),
        id="publish-build",
    ),
    pytest.param(
        (
            ".github/workflows/release.yml",
            "gh workflow run publish.yml",
            "gh workflow run docs.yml",
            repo_check.check_workflows,
            "dispatch",
        ),
        id="release-dispatch",
    ),
    pytest.param(
        (
            ".github/dependabot.yml",
            'package-ecosystem: "uv"',
            'package-ecosystem: "pip"',
            repo_check.check_workflows,
            "uv.lock",
        ),
        id="dependabot-pip",
    ),
    pytest.param(
        (
            "Makefile",
            "\tuv run pre-commit install\n",
            "",
            repo_check.check_workflows,
            "pre-commit install",
        ),
        id="make-precommit-missing",
    ),
    pytest.param(
        (
            "Makefile",
            "\tuv run pre-commit install\n",
            "\tuv run pre-commit install\n\tuv run pre-commit install --hook-type commit-msg\n",
            repo_check.check_workflows,
            "one pre-commit install",
        ),
        id="make-precommit-twice",
    ),
    pytest.param(
        (
            ".pre-commit-config.yaml",
            "default_install_hook_types: [pre-commit, commit-msg, pre-push]\n",
            "",
            repo_check.check_workflows,
            "default_install_hook_types",
        ),
        id="precommit-hook-types",
    ),
    pytest.param(
        (".vscode/settings.json", None, None, repo_check.check_json_files, "not valid JSON"),
        id="invalid-json",
    ),
    pytest.param(
        (
            ".devcontainer/devcontainer.json",
            "ghcr.io/va-h/devcontainers-features/uv:1",
            "astral-sh/uv-feature",
            repo_check.check_json_files,
            "uv feature",
        ),
        id="devcontainer-feature",
    ),
    pytest.param(
        (
            "src/demo_pkg/__init__.py",
            'version("demo-pkg")',
            'version("other")',
            repo_check.check_json_files,
            "importlib.metadata.version",
        ),
        id="init-version",
    ),
    pytest.param(
        ("src/demo_pkg/__main__.py", "main()", "pass", repo_check.check_json_files, "call main()"),
        id="main-missing",
    ),
    pytest.param(
        (
            "docs/requirements-rtd.txt",
            "mkdocstrings",
            "mkdocs",
            repo_check.check_json_files,
            "mkdocstrings",
        ),
        id="rtd-mkdocstrings",
    ),
    pytest.param(
        (
            "mkdocs.yml",
            "paths: [src]",
            "paths: [.]",
            repo_check.check_json_files,
            r"paths: \[src\]",
        ),
        id="mkdocs-paths",
    ),
]


@pytest.mark.parametrize("case", CASES)
def test_check_rejects_broken_project(project: Path, case: tuple) -> None:
    rel, old, new, check, match = case
    if rel == "Makefile" and old is None:
        (project / rel).unlink()
    elif rel == "README.md" and old is None:
        with (project / rel).open("a", encoding="utf-8") as handle:
            handle.write("\n{{ broken }}\n")
    elif rel == ".vscode/settings.json" and old is None:
        with (project / rel).open("a", encoding="utf-8") as handle:
            handle.write("\n{")
    elif match == "matrix.os":
        path = project / rel
        path.write_text(
            path.read_text(encoding="utf-8").replace("$" + "{{ matrix.os }}", "ubuntu-latest"),
            encoding="utf-8",
        )
    elif match == "deptry":
        path = project / rel
        path.write_text(
            path.read_text(encoding="utf-8").replace("[tool.deptry", "[tool.deptry2"),
            encoding="utf-8",
        )
    elif match == "timeout":
        path = project / rel
        path.write_text(
            "\n".join(
                line
                for line in path.read_text(encoding="utf-8").splitlines()
                if "timeout-minutes" not in line
            )
            + "\n",
            encoding="utf-8",
        )
    elif match == "mkdocstrings":
        path = project / rel
        path.write_text(
            path.read_text(encoding="utf-8").replace("mkdocstrings", "mkdocs"), encoding="utf-8"
        )
    else:
        _mutate(project, rel, old, new)
    with pytest.raises(CheckFailed, match=match):
        check(project, ANSWER)
