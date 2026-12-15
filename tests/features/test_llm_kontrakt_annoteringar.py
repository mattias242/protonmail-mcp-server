"""BDD: tool annotations as the client sees them in list_tools (llm-kontrakt)."""
import asyncio

import pytest
from pytest_bdd import parsers, scenarios, then, when

from tests import sdk_support as sdk
from tests.llm_kontrakt_support import client_session

scenarios("llm_kontrakt_annoteringar.feature")


@pytest.fixture
def listed(monkeypatch):
    async def run():
        async with client_session(monkeypatch) as session:
            return (await session.list_tools()).tools

    return run


@when("the client lists the tools", target_fixture="tools")
def list_tools(listed):
    return {t.name: t for t in asyncio.run(listed())}


def _hint(tools, name, hint):
    """An annotation in wire format (camelCase), None if it is missing."""
    return sdk.wire(tools[name].annotations).get(hint)


@then("every tool should have a title")
def every_tool_has_title(tools):
    for tool in tools.values():
        assert tool.title, tool.name
        assert tool.annotations is not None and tool.annotations.title == tool.title, tool.name


@then("every tool should have annotations for read-only, destructive, idempotent and open world")
def every_tool_has_hints(tools):
    for tool in tools.values():
        ann = sdk.wire(tool.annotations)
        hints = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
        for hint in (ann.get(h) for h in hints):
            assert isinstance(hint, bool), tool.name


@then(parsers.parse("{name:w} should be read-only"))
def read_only(tools, name):
    assert _hint(tools, name, "readOnlyHint") is True
    assert _hint(tools, name, "destructiveHint") is False


@then(parsers.parse("{name:w} should not reach the outside world"))
def closed_world(tools, name):
    assert _hint(tools, name, "openWorldHint") is False


@then(parsers.parse("{name:w} should reach the outside world"))
def open_world(tools, name):
    assert _hint(tools, name, "openWorldHint") is True


@then(parsers.parse("{name:w} should not be destructive"))
def not_destructive(tools, name):
    assert _hint(tools, name, "readOnlyHint") is False
    assert _hint(tools, name, "destructiveHint") is False


@then(parsers.parse("{name:w} should be destructive"))
def destructive(tools, name):
    assert _hint(tools, name, "readOnlyHint") is False
    assert _hint(tools, name, "destructiveHint") is True


@then(parsers.parse("{name:w} should be idempotent"))
def idempotent(tools, name):
    assert _hint(tools, name, "idempotentHint") is True
