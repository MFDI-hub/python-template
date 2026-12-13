"""Validate the built sdist and wheel before publishing.

Run through `uv run python devtools/check_dist.py` after `uv build`.
The checks are intentionally distribution-level (metadata, py.typed, sdist
contents, placeholder values) rather than import-level; CI also imports both
artifacts in an isolated environment.
"""

from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BANNED_SDIST_PARTS = (
    "/.github/",
    "/.devcontainer/",
    "/.vscode/",
    "/uv.lock",
    "/package.json",
    "/.releaserc.yml",
)


def fail(message: str) -> NoReturn:
    """Exit with a publication-blocking error."""
    raise SystemExit(f"check_dist: {message}")


def module_name() -> str:
    """Return the single package name under src/."""
    modules = [p.name for p in (ROOT / "src").iterdir() if p.is_dir()]
    if len(modules) != 1:
        fail(f"expected one package under src/, found {modules}")
    return modules[0]


def check_wheel(wheel: Path, module: str) -> None:
    """Check the wheel contains the typed marker and required metadata."""
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if f"{module}/py.typed" not in names:
            fail(f"{wheel.name} is missing {module}/py.typed")
        metadata_name = next((name for name in names if name.endswith(".dist-info/METADATA")), None)
        if metadata_name is None:
            fail(f"{wheel.name} has no METADATA")
        metadata = archive.read(metadata_name).decode("utf-8")

    required = (
        "Metadata-Version: 2.",
        "License-Expression: MIT",
        "Requires-Python: >=3.11",
        "Classifier: Typing :: Typed",
        "Project-URL: Issues,",
        "Project-URL: Changelog,",
    )
    for line in required:
        if line not in metadata:
            fail(f"{wheel.name} metadata is missing {line!r}")
    for placeholder in ("Summary: changeme", "Author-email: changeme"):
        if placeholder in metadata:
            fail(f"{wheel.name} still contains the placeholder {placeholder!r}")


def check_sdist(sdist: Path, module: str) -> None:
    """Check the sdist is source-only and still contains the package."""
    with tarfile.open(sdist) as archive:
        names = archive.getnames()
    if not any(name.endswith(f"/src/{module}/py.typed") for name in names):
        fail(f"{sdist.name} is missing src/{module}/py.typed")
    leaked = [name for name in names if any(part in f"/{name}" for part in BANNED_SDIST_PARTS)]
    if leaked:
        fail(f"{sdist.name} contains CI/tooling files: {leaked[:5]}")


def main() -> int:
    """Validate exactly one sdist and one wheel in dist/."""
    wheels = sorted(DIST.glob("*.whl"))
    sdists = sorted(DIST.glob("*.tar.gz"))
    if len(wheels) != 1:
        fail(f"expected one wheel in dist/, found {[p.name for p in wheels]}")
    if len(sdists) != 1:
        fail(f"expected one sdist in dist/, found {[p.name for p in sdists]}")
    module = module_name()
    check_wheel(wheels[0], module)
    check_sdist(sdists[0], module)
    print(f"check_dist: {wheels[0].name} and {sdists[0].name} look publishable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
