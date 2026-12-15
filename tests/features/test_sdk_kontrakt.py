"""BDD: the MCP contract compared with the reference file (characterisation before an SDK change)."""
import asyncio
import inspect

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests import sdk_kontrakt_support as kontrakt

scenarios("sdk_kontrakt.feature")


@pytest.fixture
def state():
    return {}


@when("an MCP client connects and lists tools, resources, resource templates and prompts")
def connect_and_list(monkeypatch, state):
    state["listing"] = asyncio.run(kontrakt.listing(monkeypatch))


@then("serverInfo, the instructions and the capabilities should be as in the snapshot file")
def server_matches(state):
    kontrakt.check("server", state["listing"]["server"])


@then("the tools' names, titles, schemas and annotations should be as in the snapshot file")
def tools_match(state):
    assert len(state["listing"]["tools"]) == 29
    kontrakt.check("tools", state["listing"]["tools"])


@then("the resources, resource templates and prompts should be as in the snapshot file")
def resources_match(state):
    for section in ("resources", "resourceTemplates", "prompts"):
        kontrakt.check(section, state["listing"][section])


@when("an MCP client makes calls that give errors")
def make_errors(monkeypatch, state):
    state["errors"] = asyncio.run(kontrakt.errors(monkeypatch))


@then("the errors should be as in the snapshot file")
def errors_match(state):
    kontrakt.check("errors", state["errors"])


@then("the server's own error messages should reach the client in full")
def own_errors_intact(state):
    for key, phrase in kontrakt.OWN_ERRORS.items():
        assert phrase in kontrakt.error_text(state["errors"][key]), key


@then("no resource error should have an English prefix from the SDK")
def no_sdk_prefix(state):
    for key, result in state["errors"].items():
        if key.startswith("resurs_"):
            assert not kontrakt.error_text(result).startswith(kontrakt.SDK_PREFIXES), key


@given("the server is read-only")
def read_only(state):
    state["read_only"] = True


@when(parsers.parse('an MCP client calls "{tool}"'))
def call_tool(monkeypatch, state, tool):
    args = {"to": "anna@exempel.se", "subject": "Hej", "body": "Hej Anna"}
    state["result"] = asyncio.run(kontrakt.policy_refusal(monkeypatch, tool, args))


@then(parsers.parse('the call should give an error that mentions "{text}"'))
def refused(state, text):
    result = state["result"]
    message = result.get("text") or result.get("mcp_error", "")
    assert result.get("isError") or "mcp_error" in result
    assert text in message, message


@then(parsers.parse('the error should not start with "{prefix}"'))
def no_prefix(state, prefix):
    result = state["result"]
    assert not (result.get("text") or result.get("mcp_error", "")).startswith(prefix)


@then("no tool description should have the docstring's indentation or trailing blank lines")
def descriptions_are_clean(state):
    # Python 3.13+ strips the docstring's indentation at compile time, 3.12 does not;
    # the model is to get the same text whichever Python the server runs on
    for tool in state["listing"]["tools"]:
        assert tool["description"] == inspect.cleandoc(tool["description"]), tool["name"]
