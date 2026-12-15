"""BDD steps for feat_sprak.feature: PROTONMAIL_LANGUAGE as the client sees it."""
import asyncio

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import i18n_en
from tests.llm_kontrakt_support import client_session

scenarios("feat_sprak.feature")


@pytest.fixture
def state():
    return {}


@given("the server runs without a language setting")
def no_language(monkeypatch):
    monkeypatch.delenv("PROTONMAIL_LANGUAGE", raising=False)


@given(parsers.parse('the server runs with the language "{language}"'))
def with_language(monkeypatch, language):
    monkeypatch.setenv("PROTONMAIL_LANGUAGE", language)


@given(parsers.parse('the Swedish description of "{name}" has changed since the translation'))
def stale_translation(monkeypatch, name):
    tools = dict(i18n_en.TOOLS)
    tools[name] = tools[name]._replace(sv="000000000000")
    monkeypatch.setattr(i18n_en, "TOOLS", tools)


def _list(monkeypatch, method):
    async def run():
        async with client_session(monkeypatch) as session:
            if method == "resources":
                return (await session.list_resources()).resources, (
                    await session.list_resource_templates()
                ).resource_templates
            return getattr(await getattr(session, f"list_{method}")(), method)

    return asyncio.run(run())


@when("the client lists the tools")
def list_tools(state, monkeypatch):
    state["tools"] = {t.name: t for t in _list(monkeypatch, "tools")}


@when("the client lists the prompts")
def list_prompts(state, monkeypatch):
    state["prompts"] = {p.name: p for p in _list(monkeypatch, "prompts")}


@when("the client lists the resources")
def list_resources(state, monkeypatch):
    resources, templates = _list(monkeypatch, "resources")
    state["resources"] = {str(r.uri): r for r in resources}
    state["templates"] = {t.uri_template: t for t in templates}


@then(parsers.parse('the tool "{name}" should have the title "{title}"'))
def tool_title(state, name, title):
    assert state["tools"][name].title == title


@then(parsers.parse('the annotation for "{name}" should have the title "{title}"'))
def annotation_title(state, name, title):
    assert state["tools"][name].annotations.title == title


@then(parsers.parse('the description of "{name}" should start with "{text}"'))
def description_starts(state, name, text):
    assert state["tools"][name].description.startswith(text)


@then("no tool should have been renamed")
def names_unchanged(state):
    assert set(state["tools"]) == set(i18n_en.TOOLS)


@then(parsers.parse('the parameter "{param}" in "{name}" should be described with "{text}"'))
def param_description(state, param, name, text):
    assert text in state["tools"][name].input_schema["properties"][param]["description"]


@then(parsers.parse('the prompt "{name}" should have the title "{title}"'))
def prompt_title(state, name, title):
    assert state["prompts"][name].title == title


@then(parsers.parse('the argument "{arg}" in "{name}" should be described with "{text}"'))
def prompt_argument(state, arg, name, text):
    (argument,) = [a for a in state["prompts"][name].arguments if a.name == arg]
    assert text in argument.description


@then(parsers.parse('the resource "{uri}" should have the title "{title}"'))
def resource_title(state, uri, title):
    assert state["resources"][uri].title == title


@then(parsers.parse('the resource template "{template}" should have the title "{title}"'))
def template_title(state, template, title):
    assert state["templates"][template].title == title
