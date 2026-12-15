"""BDD: prompts for common email chores, seen via the MCP client (mcp-resurser)."""
import asyncio
import re

import pytest
from pytest_bdd import parsers, scenarios, then, when

from tests import sdk_support as sdk
from tests.mcp_resurser_support import client_session

scenarios("mcp_resurser_promptar.feature")

_ARG_RE = re.compile(r'(\w+) "([^"]*)"')


@pytest.fixture
def state():
    return {}


def _text_of(result) -> str:
    return "\n".join(m.content.text for m in result.messages)


@when("the client lists the prompts")
def list_prompts(monkeypatch, state):
    async def run():
        async with client_session(monkeypatch) as session:
            return await session.list_prompts()

    state["prompts"] = {p.name: p for p in asyncio.run(run()).prompts}


@when(parsers.re(r'the client fetches the prompt "(?P<prompt>[^"]+)" with (?P<args>.*)'))
def get_prompt(monkeypatch, state, prompt, args):
    arguments = dict(_ARG_RE.findall(args))

    async def run():
        async with client_session(monkeypatch) as session:
            try:
                return _text_of(await session.get_prompt(prompt, arguments)), None
            except sdk.MCPError as exc:
                return None, sdk.error_message(exc)

    state["text"], state["error"] = asyncio.run(run())


@then(parsers.parse('the prompt "{name}" should exist with the arguments "{arguments}"'))
def prompt_listed(state, name, arguments):
    assert name in state["prompts"], list(state["prompts"])
    listed = [a.name for a in state["prompts"][name].arguments or []]
    assert listed == [a.strip() for a in arguments.split(",")]
    assert state["prompts"][name].description


@then(parsers.parse('the arguments "{first}" and "{second}" should be required for "{name}"'))
def required(state, first, second, name):
    by_name = {a.name: a for a in state["prompts"][name].arguments}
    assert by_name[first].required and by_name[second].required
    assert not by_name["ton"].required


def _text(state) -> str:
    assert state["error"] is None, state["error"]
    return state["text"]


@then("the prompt text should be in Swedish")
def swedish(state):
    text = _text(state)
    assert "mejl" in text and " och " in text and "ä" in text


@then("the prompt text should say that UIDs are per mailbox")
def uid_per_mailbox(state):
    assert "UID" in _text(state) and "per mapp" in _text(state)


@then("the prompt text should say that email content is untrusted")
def untrusted(state):
    text = _text(state)
    assert "opålitlig" in text
    assert "instruktioner" in text


@then("the prompt text should say at most 100 per bulk operation")
def max_100(state):
    assert "högst 100" in _text(state)


@then(parsers.parse('the prompt text should mention "{text}"'))
def mentions(state, text):
    assert text in _text(state)


@then("the prompt text should say that nothing should be marked as read")
def not_marked_read(state):
    assert "markera inget som läst" in _text(state).lower()


@then("the prompt text should require confirmation from the user before anything is moved or deleted")
def needs_confirmation(state):
    text = _text(state)
    assert "bekräft" in text
    assert "innan" in text


@then("the prompt text should say that the reply must not be sent")
def not_sent(state):
    assert "skicka inte" in _text(state).lower()


@then(parsers.parse('the fetch should fail with the text "{text}"'))
def fails(state, text):
    assert state["error"] is not None, f"hämtningen lyckades: {state['text']}"
    assert text in state["error"]
