"""Shared steps for efterfix-live: the findings from the write test against the real Bridge.

The scenarios run the real MCP tools and the real IMAPClient against
LiveBridge (tests/efterfix_live_bridge.py), which mimics what Bridge did
live: the Starred view that lags, NO on permanent deletion that deletes anyway,
and drafts that become orphaned in All Mail.
"""
import asyncio

import pytest
from pytest_bdd import given, parsers, then

from protonmail_mcp import imap_client
from tests.efterfix_live_bridge import make_client


@pytest.fixture
def bridge(monkeypatch, mock_ctx):
    monkeypatch.setattr(imap_client, "_GONE_TIMEOUT", 0.2)
    monkeypatch.setattr(imap_client, "_GONE_INTERVAL", 0.01)
    imap, fake = make_client(monkeypatch)
    mock_ctx.request_context.lifespan_context.imap = imap
    return fake


def run_tool(bridge, coro) -> None:
    try:
        bridge.result = asyncio.run(coro)
    except ValueError as e:
        bridge.errors.append(str(e))


def uid_list(text: str) -> list[str]:
    return [u.strip() for u in text.split(",") if u.strip()]


@given(parsers.parse('the email "{mid}" is starred with UID "{uid}" in "{mailbox}" and UID "{suid}" in Starred'))
def starred_mail(bridge, mid, uid, mailbox, suid):
    bridge.put_mail(mailbox, uid, mid, flags=("\\Flagged",))
    bridge.put("Starred", suid, mid)


@given(parsers.parse('the email "{mid}" is in "{mailbox}" with UID "{uid}" and in All Mail with UID "{auid}"'))
def mail_in(bridge, mid, mailbox, uid, auid):
    bridge.put_mail(mailbox, uid, mid, all_mail_uid=auid)


@given(parsers.parse('the draft "{mid}" is in "{mailbox}" with UID "{uid}" and in All Mail with UID "{auid}"'))
def draft_in(bridge, mid, mailbox, uid, auid):
    bridge.put_mail(mailbox, uid, mid, draft=True, all_mail_uid=auid)


@given(parsers.parse('Bridge answers NO with Code=2501 to permanent deletion in "{mailbox}" but still deletes shortly afterwards'))
def no_then_vanish(bridge, mailbox):
    bridge.no_then_vanish[mailbox] = [1, 1]


@given(parsers.parse('Bridge answers NO with Code=2501 to permanent deletion in "{mailbox}" and the emails remain'))
def no_and_stays(bridge, mailbox):
    bridge.no_then_vanish[mailbox] = [10**9, 1]


@then("the tool should answer that it succeeded")
def tool_ok(bridge):
    assert not bridge.errors, bridge.errors
    assert bridge.result is True or (isinstance(bridge.result, dict) and not bridge.result["failed"]), bridge.result


@then(parsers.parse('the tool should answer that UID "{uids}" succeeded'))
def bulk_ok(bridge, uids):
    assert not bridge.errors, bridge.errors
    assert bridge.result == {"ok": uid_list(uids), "failed": []}


@then(parsers.parse('the tool should give an error that mentions "{text}"'))
def tool_error(bridge, text):
    errors = list(bridge.errors)
    if isinstance(bridge.result, dict):
        errors += [f["error"] for f in bridge.result.get("failed", [])]
    assert any(text in e for e in errors), errors


@then(parsers.parse('the email "{mid}" should only be in "{views}"'))
def only_in(bridge, mid, views):
    assert bridge.views_of(mid) == uid_list(views)


@then(parsers.parse('the email "{mid}" should not be in any view, not even All Mail'))
def gone(bridge, mid):
    assert bridge.views_of(mid) == []


@then(parsers.parse('the email "{mid}" should not be starred'))
def not_flagged(bridge, mid):
    assert "\\Flagged" not in bridge.messages[mid]["flags"]


@then("Bridge should never have received EXPUNGE without a UID")
def no_plain_expunge(bridge):
    assert not bridge.sent("EXPUNGE")
