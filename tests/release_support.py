"""Helpers for the version tests (release): pyproject.toml is the only source of the version.

The package, the server's serverInfo and CHANGELOG.md are to give the same version as
pyproject.toml, so that whoever troubleshoots knows which version runs and what
has changed in it.
"""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"

# Keep a Changelog: "## [0.3.0] - 2026-10-15" or "## [Unreleased]"
_SECTION_RE = re.compile(r"^## \[(?P<version>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2}))?\s*$", re.M)
# The link definitions at the bottom: "[0.3.0]: https://…"
_LINK_RE = re.compile(r"^\[(?P<version>[^\]]+)\]: (?P<url>\S+)\s*$", re.M)


def pyproject_version() -> str:
    """The version in pyproject.toml (the project's only version source)."""
    with PYPROJECT.open("rb") as fh:
        return tomllib.load(fh)["project"]["version"]


def changelog_sections(text: str) -> list[tuple[str, str | None]]:
    """(version, date) for every version section, in the order they appear."""
    return [(m["version"], m["date"]) for m in _SECTION_RE.finditer(text)]


def changelog_links(text: str) -> dict[str, str]:
    """Version → URL from the link definitions."""
    return {m["version"]: m["url"] for m in _LINK_RE.finditer(text)}


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))

