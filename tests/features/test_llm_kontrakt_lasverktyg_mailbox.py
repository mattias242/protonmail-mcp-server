"""BDD: mailbox obligatorisk i get_email/get_email_headers, råa rubriker (llm-kontrakt, K4/K5)."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests import sdk_support as sdk
from tests.llm_kontrakt_support import client_session, text_of

scenarios("llm_kontrakt_lasverktyg_mailbox.feature")

RAW = b"From: a@example.com\r\nSubject: Hej\r\nMessage-ID: <m@x>\r\n\r\nText\r\n"


@pytest.fixture
def imap():
    imap = AsyncMock()
    imap.get_message.return_value = RAW
    imap.get_message_headers.return_value = {"from": "a@example.com", "subject": "Hej"}
    return imap


def _call(monkeypatch, imap, tool, args):
    async def run():
        async with client_session(monkeypatch, imap=imap) as session:
            return await session.call_tool(tool, args)

    return asyncio.run(run())


def _tools(monkeypatch):
    async def run():
        async with client_session(monkeypatch) as session:
            return {t.name: t for t in (await session.list_tools()).tools}

    return asyncio.run(run())


@given(parsers.parse('"{mailbox}" has the email with UID "{uid}"'))
def has_message(imap, mailbox, uid):
    pass  # attrappen svarar för alla UID:n; kontrollen är vilken mapp som efterfrågas


@when(parsers.parse('I call {tool:w} with uid "{uid}" without a mailbox'), target_fixture="result")
def call_without_mailbox(monkeypatch, imap, tool, uid):
    return _call(monkeypatch, imap, tool, {"uid": uid})


@when(parsers.parse('I call {tool:w} with uid "{uid}" in the mailbox "{mailbox}"'), target_fixture="result")
def call_with_mailbox(monkeypatch, imap, tool, uid, mailbox):
    return _call(monkeypatch, imap, tool, {"uid": uid, "mailbox": mailbox})


@when(parsers.parse("I read the schema for {tool:w}"), target_fixture="tool")
def read_schema(monkeypatch, tool):
    return _tools(monkeypatch)[tool]


@then("the call should be rejected because mailbox is missing")
def rejected(result):
    assert sdk.wire(result).get("isError")
    assert "mailbox" in text_of(result)


@then("no email should have been read")
def nothing_read(imap):
    imap.get_message.assert_not_called()
    imap.get_message_headers.assert_not_called()


@then(parsers.parse('the email with UID "{uid}" should have been read in "{mailbox}"'))
def read_in(imap, result, uid, mailbox):
    assert not sdk.wire(result).get("isError"), text_of(result)
    calls = imap.get_message.call_args_list + imap.get_message_headers.call_args_list
    assert [c.args for c in calls] == [(mailbox, uid)]


@then("mailbox should be required without a default")
def mailbox_required(tool):
    schema = sdk.wire(tool)["inputSchema"]
    assert "mailbox" in schema["required"]
    assert "default" not in schema["properties"]["mailbox"]


@then("the description should say that the UID is per mailbox")
def says_per_folder(tool):
    assert "UID:n gäller per mapp" in tool.description


@then("the description should say that the values are raw and that RFC 2047-encoded words are not decoded")
def says_raw(tool):
    assert "råa" in tool.description.lower() or "RÅA" in tool.description
    assert "RFC 2047" in tool.description and "avkodas inte" in tool.description


@then("the description should say that a missing header is not included as a key")
def says_missing_keys(tool):
    assert "saknas" in tool.description and "nyckel" in tool.description


@then("the description should point to get_email for readable text")
def refers_to_get_email(tool):
    assert "get_email" in tool.description.replace("get_email_headers", "")
