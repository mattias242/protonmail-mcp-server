"""Shared steps for the mailbox name scenarios (fix-mappnamn).

The scenarios run the real MCP tools and the real IMAPClient. Only the
aioimaplib connection is mocked, so what is checked is what Bridge
sends in LIST and what Bridge gets back in the next command.
"""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pytest_bdd import given, parsers, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.tools.mailboxes import get_mailbox_status, list_mailboxes

# The content of an IMAP quoted-string (RFC 3501): everything except " and \, or an escaped character
_WIRE = r'(?P<wire>(?:[^"\\]|\\.)*)'


@pytest.fixture
def bridge(monkeypatch, mock_ctx):
    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    imap = IMAPClient(Settings())
    imap._client = AsyncMock()
    imap._client.noop.return_value = SimpleNamespace(result="OK", lines=[])
    imap._client.status.return_value = SimpleNamespace(
        result="OK", lines=['"x" (MESSAGES 0 UNSEEN 0)', "STATUS completed"]
    )
    lines: list[str] = []
    imap._client.list.side_effect = lambda *args: SimpleNamespace(
        result="OK", lines=[*lines, "LIST completed"]
    )
    mock_ctx.request_context.lifespan_context.imap = imap
    return SimpleNamespace(imap=imap, lines=lines, wire_names=[], errors=[])


def _add_list_line(bridge, wire: str, attrs: str) -> None:
    bridge.lines.append(f'({attrs}) "/" "{wire}"')
    bridge.wire_names.append(wire)


@given(parsers.re(rf'Bridge lists the mailbox "{_WIRE}"$'))
def bridge_lists(bridge, wire):
    _add_list_line(bridge, wire, "\\Unmarked")


@given(parsers.re(rf'Bridge lists the mailbox "{_WIRE}" with the attributes "(?P<attrs>[^"]*)"$'))
def bridge_lists_with_attrs(bridge, wire, attrs):
    _add_list_line(bridge, wire, attrs)


@when("I list the mailboxes", target_fixture="mappar")
def list_folders(mock_ctx, bridge):
    return asyncio.run(list_mailboxes(mock_ctx))


@when(parsers.parse('I fetch the status of "{name}"'))
def status_for(mock_ctx, bridge, name):
    try:
        asyncio.run(get_mailbox_status(mock_ctx, name))
    except ValueError as e:
        bridge.errors.append(str(e))


@when("I fetch the status of every listed mailbox")
def status_for_each(mock_ctx, bridge, mappar):
    for mapp in mappar:
        try:
            asyncio.run(get_mailbox_status(mock_ctx, mapp["name"]))
        except ValueError as e:
            bridge.errors.append(str(e))


@then(parsers.parse('the mailbox "{name}" should be in the list'))
def folder_listed(mappar, name):
    names = [m["name"] for m in mappar]
    assert name in names, names


@then(parsers.re(rf'Bridge should have received the mailbox name "{_WIRE}"$'))
def bridge_received(bridge, wire):
    assert bridge.errors == []
    assert bridge.imap._client.status.call_args.args[0] == f'"{wire}"'


@then("Bridge should have received back exactly the names that were listed")
def bridge_received_all(bridge):
    assert bridge.errors == []
    sent = [c.args[0] for c in bridge.imap._client.status.call_args_list]
    assert sent == [f'"{w}"' for w in bridge.wire_names]


@when("I fetch the status of a mailbox whose name contains a line break")
def status_for_crlf(mock_ctx, bridge):
    status_for(mock_ctx, bridge, "INBOX\r\nA1 DELETE INBOX")


@then("the call should be rejected as an invalid mailbox name")
def call_rejected(bridge):
    assert len(bridge.errors) == 1
    assert "Ogiltigt mailbox-namn" in bridge.errors[0]


@then("Bridge should not have received any command")
def bridge_untouched(bridge):
    # Not even a NOOP: the name must be validated before the connection is checked
    assert bridge.imap._client.method_calls == [], bridge.imap._client.method_calls
