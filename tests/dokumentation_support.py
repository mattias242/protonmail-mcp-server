"""Compares the documentation (README.md, CLAUDE.md) with the code.

README's tables of tools, resources, prompts and settings are read
as Markdown and compared with what the server actually registers and with
config.Settings. The module map in CLAUDE.md is compared with the files in
src/protonmail_mcp/. If a tool, a setting or a module is added
without the documentation following, the tests fail.

Only rows whose first cell starts with a `code word` count as table rows,
so that header rows and ordinary text do not interfere.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from unittest.mock import patch

from pydantic_core import PydanticUndefined

from tests.sdk_support import wire

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
CLAUDE_MD = ROOT / "CLAUDE.md"
PACKAGE = ROOT / "src" / "protonmail_mcp"

# The headings in README.md that the tables are under (level 2, "## ...")
TOOLS_SECTION = "Tools"
RESOURCES_SECTION = "Resources and subscriptions"
PROMPTS_SECTION = "Prompts"
SETTINGS_SECTION = "Configuration"
# The heading in CLAUDE.md that the module map is under
MODULE_MAP_SECTION = "Architecture and module map"

# Effektkolumnen i README:s verktygstabeller
READ_ONLY = "read-only"
WRITES = "writes"
DESTRUCTIVE = "destructive"
SENDS = "sends"

_ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|(.*)\|\s*$")
_FIRST_CODE_RE = re.compile(r"`([^`]*)`")


def section(text: str, heading: str, level: int = 2) -> str:
    """The text under the heading (exact heading text) up to the next heading at the same or a higher level."""
    marker = "#" * level + " "
    lines = text.splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        is_heading = re.match(r"^(#{1,%d}) " % level, line) is not None
        if inside and is_heading:
            break
        if line.strip() == marker + heading:
            inside = True
            continue
        if inside:
            out.append(line)
    if not inside:
        raise AssertionError(f"Rubriken {marker}{heading} saknas")
    return "\n".join(out)


def table_rows(text: str) -> list[tuple[str, list[str]]]:
    """(the code word in the first cell, the other cells) for every table row that starts with `code word`."""
    rows = []
    for line in text.splitlines():
        m = _ROW_RE.match(line.strip())
        if m:
            rows.append((m.group(1), [cell.strip() for cell in m.group(2).split("|")]))
    return rows


def documented_tools(readme: str) -> dict[str, str]:
    """Verktygsnamn → effekt (sista kolumnen) ur README:s verktygstabeller."""
    tools: dict[str, str] = {}
    for name, cells in table_rows(section(readme, TOOLS_SECTION)):
        if name in tools:
            raise AssertionError(f"{name} står flera gånger i verktygstabellerna")
        tools[name] = cells[-1].strip("* ")
    return tools


def effect(annotations: Any) -> str:
    """The effect README should state, from the tool's MCP annotations."""
    hints = wire(annotations)
    if hints.get("openWorldHint"):
        return SENDS
    if hints.get("readOnlyHint"):
        return READ_ONLY
    if hints.get("destructiveHint"):
        return DESTRUCTIVE
    return WRITES


async def registered_tools() -> dict[str, str]:
    """Tool name → effect for what the server registers.

    With the default settings: tools/list leaves out tools that the settings
    switch off (policy.hidden_tools), and README must list everything the
    server has. From pull request #6 by Mitch Lindgren.
    """
    from protonmail_mcp import config, server

    server.register_tools()
    settings = config.Settings(username="u", password="p", _env_file=None)
    with patch.object(config, "get_settings", return_value=settings):
        tools = await server.mcp.list_tools()
    return {t.name: effect(t.annotations) for t in tools}


async def registered_resources() -> set[str]:
    from protonmail_mcp import server

    server.register_tools()
    uris = {str(r.uri) for r in await server.mcp.list_resources()}
    return uris | {wire(t)["uriTemplate"] for t in await server.mcp.list_resource_templates()}


async def registered_prompts() -> set[str]:
    from protonmail_mcp import server

    server.register_tools()
    return {p.name for p in await server.mcp.list_prompts()}


def documented_names(readme: str, heading: str) -> set[str]:
    return {name for name, _ in table_rows(section(readme, heading))}


def _render_default(value: Any) -> str:
    if value is PydanticUndefined:
        return "required"
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def expected_settings() -> dict[str, str]:
    """PROTONMAIL_* variable → the default value README should state, from config.Settings."""
    from protonmail_mcp.config import Settings

    prefix = Settings.model_config["env_prefix"]
    return {
        prefix + name.upper(): _render_default(field.default)
        for name, field in Settings.model_fields.items()
    }


def documented_settings(readme: str) -> dict[str, str]:
    """PROTONMAIL_* variable → default value (second column) from README's settings table.

    The default value is the first `code word` in the cell, otherwise the whole cell
    (e.g. — or required).
    """
    settings: dict[str, str] = {}
    for name, cells in table_rows(section(readme, SETTINGS_SECTION)):
        if not name.startswith("PROTONMAIL_"):
            continue
        m = _FIRST_CODE_RE.search(cells[0])
        settings[name] = m.group(1) if m else cells[0]
    return settings


def source_modules() -> set[str]:
    """All modules in the package, as paths relative to src/protonmail_mcp/ (e.g. tools/send.py)."""
    return {
        p.relative_to(PACKAGE).as_posix()
        for p in PACKAGE.rglob("*.py")
        if "__pycache__" not in p.parts
    }


def documented_modules(claude_md: str) -> set[str]:
    """The modules in the module map in CLAUDE.md: rows that start with `x.py` or `tools/x.py`."""
    return {name for name, _ in table_rows(section(claude_md, MODULE_MAP_SECTION))}
