"""BDD: the mailbox as MCP resources, seen via the MCP client (mcp-resurser)."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import resources
from tests import sdk_support as sdk
from tests.mcp_resurser_support import (
    RAW_EMAIL,
    client_session,
    fake_imap,
    imap_protocol_mock,
    read_or_error,
)

scenarios("mcp_resurser.feature")


@pytest.fixture
def state():
    return {"imap": fake_imap()}


def _run(monkeypatch, state, action):
    async def run():
        async with client_session(monkeypatch, imap=state["imap"]) as session:
            return await action(session)

    return asyncio.run(run())


def _read(monkeypatch, state, uri):
    state["uri"] = uri
    text, error = _run(monkeypatch, state, lambda s: read_or_error(s, uri))
    if error is not None:
        state["error"] = error
    else:
        state["text"] = text


def _message(uid: str) -> dict:
    return {"uid": uid, "from": "anna@example.com", "subject": "Hej", "date": "", "flags": []}


# --- Given ---------------------------------------------------------------


@given(parsers.parse('the mailbox has the folders "{first}" and "{second}"'))
def has_mailboxes(state, first, second):
    state["imap"].list_mailboxes.return_value = [
        {"name": name, "type": "system", "selectable": True, "special_use": None}
        for name in (first, second)
    ]


@given(parsers.parse('the mailbox "{mailbox}" has {total:d} emails of which {unseen:d} unread'))
def mailbox_has(state, mailbox, total, unseen):
    state["imap"].get_mailbox_status.return_value = {"messages": total, "unseen": unseen}
    state["imap"].list_messages.return_value = {
        "messages": [_message(str(uid)) for uid in range(total, 0, -1)],
        "total": total,
        "page": 1,
        "pages": 1,
        "has_more": False,
    }


@given(parsers.parse('the mailbox "{mailbox}" does not exist'))
def mailbox_missing(state, mailbox):
    state["imap"].get_mailbox_status.side_effect = ValueError(
        f"Mappen finns inte eller kan inte läsas: {mailbox!r} (NO)"
    )


@given(parsers.parse('the email with UID {uid} in "{mailbox}" exists'))
def email_exists(state, uid, mailbox):
    state["imap"].get_message.return_value = RAW_EMAIL


@given(parsers.parse('the email with UID {uid} in "{mailbox}" does not exist'))
def email_missing(state, uid, mailbox):
    state["imap"].get_message.return_value = None


@given(parsers.parse('an IMAP connection where the email with UID {uid} in "{mailbox}" exists'))
def real_imap_client(state, monkeypatch, uid, mailbox):
    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    from protonmail_mcp.config import Settings
    from protonmail_mcp.imap_client import IMAPClient

    imap = IMAPClient(Settings())
    imap._client = imap_protocol_mock()
    raw = bytearray(RAW_EMAIL)
    imap._client.uid = AsyncMock(return_value=SimpleNamespace(
        result="OK", lines=[f"1 FETCH (UID {uid} BODY[] {{{len(raw)}}}", raw, ")", "Fetch completed"],
    ))
    state["imap"] = imap


@given("the connection to Bridge is refused")
def bridge_down(state):
    state["imap"].list_mailboxes.side_effect = ConnectionRefusedError(
        61, "Connect call failed ('127.0.0.1', 1143)"
    )


# --- When ----------------------------------------------------------------


@when("the client lists the resources")
def list_resources(monkeypatch, state):
    async def action(session):
        return await session.list_resources(), await session.list_resource_templates()

    listed, templates = _run(monkeypatch, state, action)
    state["resources"] = [str(r.uri) for r in listed.resources]
    state["templates"] = [t["uriTemplate"] for t in sdk.wire(templates)["resourceTemplates"]]


@when(parsers.parse('the client reads the resource "{uri}"'))
def read_uri(monkeypatch, state, uri):
    _read(monkeypatch, state, uri)


@when(parsers.parse('the client reads the mailbox resource for "{mailbox}"'))
def read_mailbox(monkeypatch, state, mailbox):
    _read(monkeypatch, state, resources.mailbox_uri(mailbox))


@when(parsers.parse('the client reads the email resource for UID {uid} in "{mailbox}"'))
def read_email(monkeypatch, state, uid, mailbox):
    state["uid"], state["mailbox"] = uid, mailbox
    _read(monkeypatch, state, resources.email_uri(mailbox, uid))


# --- Then ----------------------------------------------------------------


@then(parsers.parse('the resource "{uri}" should exist'))
def resource_listed(state, uri):
    assert uri in state["resources"]


@then(parsers.parse('the resource template "{template}" should exist'))
def template_listed(state, template):
    assert template in state["templates"]


@then(parsers.parse('the content should be JSON with the mailbox "{mailbox}"'))
def json_with_mailbox(state, mailbox):
    assert "error" not in state, state.get("error")
    data = json.loads(state["text"])
    assert mailbox in [m["name"] for m in data["mailboxes"]]


@then(parsers.parse('the URI should be "{uri}"'))
def uri_is(state, uri):
    assert state["uri"] == uri


@then(parsers.parse('the mailbox "{mailbox}" should have been read from Bridge'))
def mailbox_read(state, mailbox):
    assert "error" not in state, state.get("error")
    state["imap"].get_mailbox_status.assert_awaited_with(mailbox)
    assert state["imap"].list_messages.await_args.args[0] == mailbox


@then(parsers.parse("the content should show {total:d} emails of which {unseen:d} unread"))
def shows_counts(state, total, unseen):
    data = json.loads(state["text"])
    assert (data["messages"], data["unseen"]) == (total, unseen)


@then(parsers.parse('the content should list the latest emails with the mailbox "{mailbox}"'))
def lists_recent(state, mailbox):
    data = json.loads(state["text"])
    assert data["mailbox"] == mailbox
    assert data["recent"], "inga mejl i recent"
    for message in data["recent"]:
        assert message["mailbox"] == mailbox
        assert message["uri"] == resources.email_uri(mailbox, message["uid"])


@then("the latest emails should have been fetched with at most 20 per page")
def at_most_20(state):
    kwargs = state["imap"].list_messages.await_args.kwargs
    assert kwargs == {"page": 1, "page_size": 20}


@then(parsers.parse('the content should be the same as get_email gives with body_format "{body_format}"'))
def same_as_get_email(monkeypatch, state, body_format):
    assert "error" not in state, state.get("error")
    args = {
        "uid": state["uid"],
        "mailbox": state["mailbox"],
        "body_format": body_format,
        "max_length": resources.EMAIL_MAX_LENGTH,
    }
    tool_result = _run(monkeypatch, state, lambda s: s.call_tool("get_email", args))
    expected = json.loads(tool_result.content[0].text)
    assert json.loads(state["text"]) == expected


@then("the content should mark the email as untrusted")
def marked_untrusted(state):
    data = json.loads(state["text"])
    assert "opålitligt" in data["untrusted_content_notice"]


@then(parsers.parse('the email should have been fetched from the mailbox "{mailbox}"'))
def fetched_from(state, mailbox):
    state["imap"].get_message.assert_awaited_with(mailbox, state["uid"])


@then("the email should not have been marked as read")
def not_marked_read(state):
    state["imap"].set_flags.assert_not_awaited()


@then("the email should have been fetched with BODY.PEEK")
def fetched_with_peek(state):
    assert "error" not in state, state.get("error")
    calls = state["imap"]._client.uid.await_args_list
    assert calls, "inget UID-kommando skickades"
    for call in calls:
        assert call.args[0].lower() == "fetch"
        assert all("BODY[" not in str(a) or "BODY.PEEK[" in str(a) for a in call.args)


@then("no flags should have changed")
def no_flags_changed(state):
    client = state["imap"]._client
    client.store.assert_not_awaited()
    for call in client.uid.await_args_list:
        assert call.args[0].lower() != "store"


@then(parsers.parse('the read should fail with the text "{text}"'))
def read_fails(state, text):
    assert "error" in state, f"läsningen lyckades: {state.get('text')}"
    assert text in state["error"]


@then("the error should not contain any stack trace")
def no_traceback(state):
    assert "Traceback" not in state["error"]
    assert "Error creating resource" not in state["error"]
    assert "Error reading resource" not in state["error"]


@then("Bridge should not have been called")
def bridge_untouched(state):
    assert not state["imap"].method_calls
