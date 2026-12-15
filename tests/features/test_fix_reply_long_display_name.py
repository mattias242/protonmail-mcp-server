"""BDD: a reply drops display names over 256 characters but keeps the address."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.reply import reply_to_email
from tests.fix_svar_support import KONTO, capture_smtp
from tests.unit.test_fix_svar_reply import _ctx, _raw

scenarios("fix_reply_long_display_name.feature")


@given(
    parsers.parse('an email from "{addr}" with a display name of {length:d} characters'),
    target_fixture="original",
)
def email_with_long_name(addr, length):
    name = "N" * length
    return {"raw": _raw(f"From: {name} <{addr}>\nTo: {KONTO}\nSubject: s"), "name": name}


@given(
    parsers.parse('an email from "{addr}" followed by {count:d} comments "{comment}"'),
    target_fixture="original",
)
def email_with_comments(addr, count, comment):
    return {"raw": _raw(f"From: {addr} {comment * count}\nTo: {KONTO}\nSubject: s"), "name": None}


@when("I reply to the email", target_fixture="sent")
def reply(original):
    with capture_smtp() as cap:
        asyncio.run(reply_to_email(_ctx(original["raw"]), mailbox="INBOX", uid="1", body="ok"))
    return {"recipients": cap.recipients, "to": str(cap.parsed["To"])}


@then(parsers.parse('the reply goes to "{addr}"'))
def goes_to(sent, addr):
    assert sent["recipients"] == [addr]


@then(parsers.parse('the reply\'s To header is exactly "{addr}"'))
def to_is(sent, addr):
    assert sent["to"] == addr


@then("the reply's To header contains the display name")
def to_has_name(sent, original):
    assert original["name"] in sent["to"]
