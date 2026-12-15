"""The language of what the client shows the human (PROTONMAIL_LANGUAGE).

The clients (Claude Desktop, Claude Code, MCP Inspector) show the tools'
titles and descriptions when they list tools and when they ask the user to
approve a call, and the titles of prompts and resources in their pickers.
With PROTONMAIL_LANGUAGE=en those texts are replaced by the catalogue in
i18n_en.py when the server lists them (server._GuardedMCPServer). The tools
are registered in Swedish as before; the names (move_email,
sammanfatta_olasta …) never change.

Fixed texts for the model (the server instructions, the prompts' text) go
through t(): the Swedish template is the source and the key (its hash) in
i18n_en.TEXTS. Error messages are built the same way (raise ValueError(i18n.t(...))).
Not translated yet: the tools' responses (note, warning) and the errors in
config.py, which runs before the language can be read.

Fail-closed: an entry whose hash does not match the Swedish text is not
used, so that the client never gets an English description of a behaviour
that has changed. The Swedish one is shown instead.
"""
from __future__ import annotations

import copy
import hashlib
from typing import Any

from . import i18n_en

LANGUAGES = ("sv", "en")
DEFAULT_LANGUAGE = "sv"


def current_language() -> str:
    """PROTONMAIL_LANGUAGE. Without valid settings (e.g. no user name) the
    default language applies; lifespan reports the error itself."""
    from pydantic import ValidationError

    from . import config

    try:
        language = getattr(config.get_settings(), "language", DEFAULT_LANGUAGE)
    except ValidationError:
        return DEFAULT_LANGUAGE
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def t(template: str, /, **values: Any) -> str:
    """A fixed text in the configured language, with the values filled in (str.format).

    template is the Swedish template. The English one is looked up in
    i18n_en.TEXTS by the template's hash; if it is missing (new or changed
    Swedish text) the Swedish one is used. Without values nothing is
    formatted, so braces in the text stay. The values are inserted as they
    are and are never interpreted as a template.
    """
    text = template
    if current_language() == "en":
        text = i18n_en.TEXTS.get(sv_hash(template), template)
    return text.format(**values) if values else text


def sv_hash(*parts: str | None) -> str:
    """Short hash of the Swedish text (title and description, or a field)."""
    text = "\x00".join(part or "" for part in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _entry(table: dict[str, i18n_en.Entry], key: str, title: str | None, description: str | None):
    entry = table.get(key)
    if entry is None or entry.sv != sv_hash(title, description):
        return None
    return entry


def _translate_fields(schema: Any) -> Any:
    """Copy of a JSON schema with the known Swedish descriptions translated."""
    if isinstance(schema, dict):
        out = {}
        for key, value in schema.items():
            if key == "description" and isinstance(value, str):
                out[key] = i18n_en.FIELDS.get(sv_hash(value), value)
            else:
                out[key] = _translate_fields(value)
        return out
    if isinstance(schema, list):
        return [_translate_fields(item) for item in schema]
    return copy.deepcopy(schema)


def _english(language: Any) -> bool:
    return language == "en"


def translate_tools(tools: list[Any], language: Any) -> list[Any]:
    """The tool list (MCP Tool) in the language; names and schemas otherwise unchanged."""
    if not _english(language):
        return tools
    result = []
    for tool in tools:
        update: dict[str, Any] = {"input_schema": _translate_fields(tool.input_schema)}
        entry = _entry(i18n_en.TOOLS, tool.name, tool.title, tool.description)
        if entry is not None:
            update["title"] = entry.title
            update["description"] = entry.description
            if tool.annotations is not None and tool.annotations.title == tool.title:
                update["annotations"] = tool.annotations.model_copy(update={"title": entry.title})
        result.append(tool.model_copy(update=update))
    return result


def translate_prompts(prompts: list[Any], language: Any) -> list[Any]:
    if not _english(language):
        return prompts
    result = []
    for prompt in prompts:
        update: dict[str, Any] = {}
        entry = _entry(i18n_en.PROMPTS, prompt.name, prompt.title, prompt.description)
        if entry is not None:
            update["title"] = entry.title
            update["description"] = entry.description
        if prompt.arguments:
            update["arguments"] = [
                arg.model_copy(update={"description": i18n_en.FIELDS.get(sv_hash(arg.description), arg.description)})
                if arg.description else arg
                for arg in prompt.arguments
            ]
        result.append(prompt.model_copy(update=update))
    return result


def prompt_description(name: str, title: str | None, description: str | None, language: Any) -> str | None:
    """The description in the response to prompts/get."""
    if not _english(language):
        return description
    entry = _entry(i18n_en.PROMPTS, name, title, description)
    return description if entry is None else entry.description


def _translate_listed(items: list[Any], table: dict[str, i18n_en.Entry], key_of) -> list[Any]:
    result = []
    for item in items:
        entry = _entry(table, key_of(item), item.title, item.description)
        if entry is None:
            result.append(item)
        else:
            result.append(item.model_copy(update={"title": entry.title, "description": entry.description}))
    return result


def translate_resources(resources: list[Any], language: Any) -> list[Any]:
    if not _english(language):
        return resources
    return _translate_listed(resources, i18n_en.RESOURCES, lambda r: str(r.uri))


def translate_templates(templates: list[Any], language: Any) -> list[Any]:
    if not _english(language):
        return templates
    return _translate_listed(templates, i18n_en.TEMPLATES, lambda t: t.uri_template)
