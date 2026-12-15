"""Shared steps for the feat-sok scenarios (extended search and get_thread).

The scenarios run the real MCP tools and the real IMAPClient. Only the
aioimaplib connection is replaced by a fake Bridge that searches in undecoded
messages, just like the real Bridge.
"""
import asyncio

import pytest
from pytest_bdd import given, parsers, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.tools.search import search_emails
from tests.feat_sok_fakebridge import FakeBridge, FakeMessage


@pytest.fixture
def bridge(monkeypatch, mock_ctx):
    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    fake = FakeBridge()
    imap = IMAPClient(Settings())
    imap._client = fake.client()
    mock_ctx.request_context.lifespan_context.imap = imap
    return fake


@pytest.fixture
def outcome():
    return {}


def _rows(datatable):
    head, *rows = datatable
    return [dict(zip(head, row)) for row in rows]


@given(parsers.re(r'a mailbox "?(?P<mailbox>[^"]+?)"? with the emails$'))
def mailbox_with_messages(bridge, mailbox, datatable):
    for row in _rows(datatable):
        headers = {
            "From": row.get("from", ""),
            "To": row.get("to", ""),
            "Cc": row.get("cc", ""),
            "Subject": row.get("subject", ""),
            "Date": row.get("date", ""),
            "Message-ID": row.get("message_id", ""),
            "In-Reply-To": row.get("in_reply_to", ""),
            "References": row.get("references", ""),
        }
        message = FakeMessage(
            uid=int(row["uid"]),
            headers=headers,
            body=row.get("body", ""),
            # In the table without a backslash (Gherkin reads "\F" as an escape): Flagged → \Flagged
            flags=["\\" + f for f in row["flags"].split()] if row.get("flags") else [],
            size=int(row.get("size") or 1000),
        )
        if row.get("content_type"):
            message.content_type = row["content_type"]
            message.parts = [p.strip() for p in row["parts"].split(",")]
        bridge.add(mailbox, message)


@given(parsers.parse('a mailbox INBOX where UID "{uid}" is the email with Message-ID "{message_id}"'))
def inbox_with_message(bridge, uid, message_id):
    original = next(m for m in bridge.boxes["All Mail"] if m.header("Message-ID") == message_id)
    bridge.add("INBOX", FakeMessage(uid=int(uid), headers=dict(original.headers)))


def _search(mock_ctx, outcome, **kwargs):
    try:
        outcome["result"] = asyncio.run(search_emails(mock_ctx, mailbox="INBOX", **kwargs))
    except ValueError as exc:
        outcome["error"] = str(exc)


@when(parsers.re(r'I search in INBOX with (?P<name>\w+) "(?P<value>[^"]*)"$'))
def search_with_string(mock_ctx, bridge, outcome, name, value):
    _search(mock_ctx, outcome, **{name: value})


@when(parsers.re(r"I search in INBOX with (?P<name>\w+) (?P<value>true|false)$"))
def search_with_bool(mock_ctx, bridge, outcome, name, value):
    _search(mock_ctx, outcome, **{name: value == "true"})


@when(parsers.re(r"I search in INBOX with (?P<name>\w+) (?P<value>\d+)$"))
def search_with_int(mock_ctx, bridge, outcome, name, value):
    _search(mock_ctx, outcome, **{name: int(value)})


@when("I search in INBOX with a text that contains a line break followed by an IMAP command")
def search_with_injection(mock_ctx, bridge, outcome):
    _search(mock_ctx, outcome, text="a\r\nX DELETE INBOX")


@then(parsers.parse('the hits should be UID "{uids}"'))
def hits_are(outcome, uids):
    assert "error" not in outcome, outcome.get("error")
    expected = [u.strip() for u in uids.split(",")]
    assert [m["uid"] for m in outcome["result"]["messages"]] == expected


@then(parsers.parse('the search should be rejected with "{text}"'))
def search_refused(outcome, text):
    assert text in outcome.get("error", ""), outcome


@then("no search command should have been sent to Bridge")
def no_search_sent(bridge):
    assert bridge.search_commands == []


# --- get_thread -------------------------------------------------------------

def _thread(mock_ctx, outcome, uid, **kwargs):
    from protonmail_mcp.tools.threads import get_thread

    try:
        outcome["result"] = asyncio.run(get_thread(mock_ctx, uid=uid, mailbox="INBOX", **kwargs))
    except ValueError as exc:
        outcome["error"] = str(exc)


@when(parsers.parse('I fetch the conversation for UID "{uid}" in INBOX'))
def fetch_thread(mock_ctx, bridge, outcome, uid):
    _thread(mock_ctx, outcome, uid)


@when(parsers.parse('I fetch the conversation for UID "{uid}" in INBOX with max_messages {limit:d}'))
def fetch_thread_limited(mock_ctx, bridge, outcome, uid, limit):
    _thread(mock_ctx, outcome, uid, max_messages=limit)


@then(parsers.parse('the conversation should consist of All Mail UIDs "{uids}" in date order'))
def thread_is(outcome, uids):
    assert "error" not in outcome, outcome.get("error")
    expected = [u.strip() for u in uids.split(",")]
    assert [m["uid"] for m in outcome["result"]["messages"]] == expected


@then(parsers.parse('every email should have mailbox "{mailbox}"'))
def every_message_in(outcome, mailbox):
    assert outcome["result"]["mailbox"] == mailbox
    assert all(m["mailbox"] == mailbox for m in outcome["result"]["messages"])


@then("the conversation should be complete")
def thread_complete(outcome):
    assert outcome["result"]["complete"] is True


@then("the conversation should not be complete")
def thread_incomplete(outcome):
    assert outcome["result"]["complete"] is False
    assert outcome["result"]["note"]


@then(parsers.parse("the conversation should contain {count:d} emails"))
def thread_count(outcome, count):
    assert len(outcome["result"]["messages"]) == count


@then(parsers.parse('the fetch should be rejected with "{text}"'))
def thread_refused(outcome, text):
    assert text in outcome.get("error", ""), outcome
