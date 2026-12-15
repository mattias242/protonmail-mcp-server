"""Gemensamma steg för etikett-, stjärn- och massoperationsscenarierna (feat-etiketter).

Scenarierna kör de riktiga MCP-verktygen och den riktiga IMAPClient mot en
låtsas-Bridge med Protons etikettsemantik (tests/feat_etiketter_bridge.py),
så det som kontrolleras är vilka IMAP-kommandon Bridge faktiskt får och var
mejlen hamnar.
"""
import asyncio

import pytest
from pytest_bdd import given, parsers, then

from tests.feat_etiketter_bridge import make_client


@pytest.fixture
def bridge(monkeypatch, mock_ctx):
    imap, fake = make_client(monkeypatch)
    mock_ctx.request_context.lifespan_context.imap = imap
    return fake


def run_tool(bridge, coro) -> None:
    """Kör ett verktyg och sparar resultatet eller felet på bridge."""
    try:
        bridge.result = asyncio.run(coro)
    except ValueError as e:
        bridge.errors.append(str(e))


def uid_list(text: str) -> list[str]:
    return [u.strip() for u in text.split(",") if u.strip()]


@given(parsers.parse('the label "{label}" exists'))
def label_exists(bridge, label):
    bridge.add_label(label)


@given(parsers.parse('the email with UID "{uid}" and Message-ID "{mid}" is in "{mailbox}"'))
def mail_with_id_in(bridge, uid, mid, mailbox):
    bridge.put(mailbox, uid, mid)


@given(parsers.parse('the emails with UID "{uids}" are in "{mailbox}"'))
def mails_in(bridge, uids, mailbox):
    for uid in uid_list(uids):
        bridge.put(mailbox, uid)


@given(parsers.parse('the email with Message-ID "{mid}" has the label "{label}" with UID "{uid}"'))
def mail_has_label(bridge, mid, label, uid):
    bridge.put(label, uid, mid)


@given(parsers.parse('Bridge refuses {command} with "{text}"'))
def bridge_refuses(bridge, command, text):
    bridge.refuse[command] = text


@then("the tool should answer that it succeeded")
def tool_succeeded(bridge):
    assert bridge.errors == []
    assert bridge.result is True


@then(parsers.parse('the tool should give an error that mentions "{text}"'))
def tool_failed(bridge, text):
    assert len(bridge.errors) == 1, (bridge.errors, bridge.result)
    assert text in bridge.errors[0], bridge.errors[0]


@then(parsers.parse('the result should have ok "{uids}" and no failures'))
def bulk_all_ok(bridge, uids):
    assert bridge.errors == []
    assert bridge.result == {"ok": uid_list(uids), "failed": []}


@then(parsers.parse('the result should have ok "{uids}" and UID "{bad}" failed with "{text}"'))
def bulk_partly_ok(bridge, uids, bad, text):
    assert bridge.errors == []
    assert bridge.result["ok"] == uid_list(uids)
    assert [f["uid"] for f in bridge.result["failed"]] == [bad]
    assert text in bridge.result["failed"][0]["error"]


@then(parsers.parse('Bridge should have received "{command}" with "{args}"'))
def bridge_got(bridge, command, args):
    sent = [" ".join(c[1:]) for c in bridge.sent(command)]
    assert args in sent, (command, bridge.commands)


@then(parsers.parse('Bridge should not have received "{command}" with "{args}"'))
def bridge_not_got_args(bridge, command, args):
    sent = [" ".join(c[1:]) for c in bridge.sent(command)]
    assert args not in sent, (command, bridge.commands)


@then(parsers.parse('Bridge should not have received "{command}"'))
def bridge_not_got(bridge, command):
    assert bridge.sent(command) == [], bridge.commands


@then("Bridge should not have received any write command")
def bridge_no_writes(bridge):
    assert bridge.writes() == [], bridge.commands


@then("Bridge should not have received any command")
def bridge_nothing(bridge):
    assert bridge.commands == [], bridge.commands


@then(parsers.parse('the email with Message-ID "{mid}" should be in "{mailbox}"'))
def mail_is_in(bridge, mid, mailbox):
    assert mailbox in bridge.views_of(mid), bridge.views


@then(parsers.parse('the email with Message-ID "{mid}" should not be in "{mailbox}"'))
def mail_not_in(bridge, mid, mailbox):
    assert mailbox not in bridge.views_of(mid), bridge.views
