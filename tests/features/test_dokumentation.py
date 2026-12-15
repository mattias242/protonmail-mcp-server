"""BDD: README.md and CLAUDE.md follow the code (documentation)."""
import asyncio

import pytest
from pytest_bdd import given, scenarios, then

from tests import dokumentation_support as docs

scenarios("dokumentation.feature")


@pytest.fixture
def context():
    return {}


@given("README.md and the registered server")
def readme_and_server(context):
    context["readme"] = docs.README.read_text(encoding="utf-8")
    context["tools"] = asyncio.run(docs.registered_tools())
    context["resources"] = asyncio.run(docs.registered_resources())
    context["prompts"] = asyncio.run(docs.registered_prompts())


@given("CLAUDE.md and the source code")
def claude_md_and_source(context):
    context["claude_md"] = docs.CLAUDE_MD.read_text(encoding="utf-8")


def _diff(documented, actual) -> str:
    return (
        f"saknas i dokumentationen: {sorted(set(actual) - set(documented))}, "
        f"finns inte i koden: {sorted(set(documented) - set(actual))}"
    )


@then("the tool tables in README.md should contain exactly the server's tools")
def tools_match(context):
    documented = docs.documented_tools(context["readme"])
    assert set(documented) == set(context["tools"]), _diff(documented, context["tools"])


@then("the effect column for every tool should match the tool's annotations")
def effects_match(context):
    documented = docs.documented_tools(context["readme"])
    wrong = {
        name: (documented[name], expected)
        for name, expected in context["tools"].items()
        if name in documented and documented[name] != expected
    }
    assert not wrong, f"fel effekt (README, annoteringar): {wrong}"


@then("the settings table in README.md should contain exactly the settings in config.py")
def settings_match(context):
    documented = docs.documented_settings(context["readme"])
    expected = docs.expected_settings()
    assert set(documented) == set(expected), _diff(documented, expected)


@then("every setting's default should match config.py")
def defaults_match(context):
    documented = docs.documented_settings(context["readme"])
    wrong = {
        name: (documented[name], default)
        for name, default in docs.expected_settings().items()
        if name in documented and documented[name] != default
    }
    assert not wrong, f"fel standardvärde (README, config.py): {wrong}"


@then("the resource table in README.md should contain exactly the server's resources and resource templates")
def resources_match(context):
    documented = docs.documented_names(context["readme"], docs.RESOURCES_SECTION)
    assert documented == context["resources"], _diff(documented, context["resources"])


@then("the prompt table in README.md should contain exactly the server's prompts")
def prompts_match(context):
    documented = docs.documented_names(context["readme"], docs.PROMPTS_SECTION)
    assert documented == context["prompts"], _diff(documented, context["prompts"])


@then("the module map in CLAUDE.md should contain exactly the modules in src/protonmail_mcp")
def modules_match(context):
    documented = docs.documented_modules(context["claude_md"])
    actual = docs.source_modules()
    assert documented == actual, _diff(documented, actual)
