"""Shared steps for the move, deletion and folder scenarios (fix-flytta).

The scenarios run the real MCP tools and the real IMAPClient against a
fake Bridge (tests/fix_flytta_bridge.py), so what is checked is which
IMAP commands Bridge actually gets.
"""
import asyncio

import pytest
from pytest_bdd import given, parsers, then

from tests.fix_flytta_bridge import make_client


@pytest.fixture
def bridge(monkeypatch, mock_ctx):
    imap, fake = make_client(monkeypatch)
    mock_ctx.request_context.lifespan_context.imap = imap
    fake.errors = []
    fake.result = None
    return fake


def run_tool(bridge, coro) -> None:
    """Runs a tool and stores the result or the error on bridge."""
    try:
        bridge.result = asyncio.run(coro)
    except ValueError as e:
        bridge.errors.append(str(e))


@given(parsers.parse('the email with UID "{uid}" is in "{mailbox}"'))
def mail_in(bridge, uid, mailbox):
    bridge.add(mailbox, uid)


@given(parsers.parse('Bridge refuses {command} with "{text}"'))
def bridge_refuses(bridge, command, text):
    bridge.refuse[command] = text


@then("the tool should answer that it succeeded")
def tool_succeeded(bridge):
    assert bridge.errors == []
    assert bridge.result is True


@then(parsers.parse('the tool should give an error that mentions "{text}"'))
def tool_failed(bridge, text):
    assert len(bridge.errors) == 1, bridge.errors
    assert text in bridge.errors[0], bridge.errors[0]


@then(parsers.parse('Bridge should have received "{command}" with "{args}"'))
def bridge_got(bridge, command, args):
    sent = [" ".join(c[1:]) for c in bridge.sent(command)]
    assert args in sent, (command, bridge.commands)


@then(parsers.parse('Bridge should not have received "{command}"'))
def bridge_not_got(bridge, command):
    assert bridge.sent(command) == [], bridge.commands


@then("Bridge should not have received any write command")
def bridge_no_writes(bridge):
    writes = {"UID MOVE", "UID COPY", "UID STORE", "UID EXPUNGE", "EXPUNGE", "CREATE", "DELETE", "RENAME"}
    assert [c for c in bridge.commands if c[0] in writes] == [], bridge.commands
