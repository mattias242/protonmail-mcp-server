"""BDD steps for fix_svar_skicka.feature (the SMTP client builds and sends)."""
import asyncio

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests.fix_svar_support import capture_smtp, header_addresses, make_client

scenarios("fix_svar_skicka.feature")


@pytest.fixture
def captured():
    with capture_smtp() as c:
        yield c


@pytest.fixture
def outcome():
    return {}


@given(parsers.parse('an SMTP client for the account "{account}"'), target_fixture="client")
def smtp_client(account):
    return make_client(account)


def _send(client, outcome, **kwargs):
    kwargs.setdefault("subject", "Hej")
    kwargs.setdefault("body", "Hejsan")
    try:
        outcome["result"] = asyncio.run(client.send_email(**kwargs))
    except Exception as exc:  # noqa: BLE001 — scenariot granskar felet
        outcome["error"] = exc


@when(parsers.re(r'I send an email to "(?P<to>[^"]+)"'))
def send_to(client, captured, outcome, to):
    _send(client, outcome, to=to)


@when(
    parsers.parse(
        'I send an email to "{to}" with a copy to "{cc}" and the reply address "{reply_to}"'
    )
)
def send_to_cc_reply_to(client, captured, outcome, to, cc, reply_to):
    _send(client, outcome, to=to, cc=cc, reply_to=reply_to)


@then(
    parsers.re(
        r'the header "(?P<name>[^"]+)" should contain "(?P<display>[^"]*)" with the address "(?P<addr>[^"]+)"'
    )
)
def header_contains(captured, name, display, addr):
    assert (display, addr) in header_addresses(captured.parsed, name)


@then(parsers.parse('the SMTP recipients should be "{recipients}"'))
def smtp_recipients(captured, recipients):
    assert captured.recipients == [r.strip() for r in recipients.split(",")]


@when(parsers.parse('I send an email without recipients but with a blind copy to "{bcc}"'))
def send_bcc_only(client, captured, outcome, bcc):
    _send(client, outcome, to=[], bcc=bcc)


@then(parsers.parse('the email should lack the header "{name}"'))
def header_missing(captured, name):
    assert name not in captured.parsed


@then(parsers.parse('the Message-ID should end with "{suffix}"'))
def message_id_suffix(captured, suffix):
    assert str(captured.parsed["Message-ID"]).endswith(suffix)


@when(parsers.parse('I send an email to "{to}" with a subject of {length:d} characters'))
def send_long_subject(client, captured, outcome, to, length):
    outcome["subject"] = ("Långt ämne " * (length // 11 + 1))[:length]
    _send(client, outcome, to=to, subject=outcome["subject"])


@when(parsers.parse('I send an email to "{to}" with the subject "{subject}"'))
def send_with_subject(client, captured, outcome, to, subject):
    _send(client, outcome, to=to, subject=subject.replace("\\n", "\n"))


@then("the email should have been sent")
def was_sent(captured, outcome):
    assert "error" not in outcome, outcome.get("error")
    assert outcome["result"] is True
    assert len(captured.sent) == 1


@then("the subject should be unchanged after the transfer")
def subject_round_trips(captured, outcome):
    assert str(captured.parsed["Subject"]) == outcome["subject"]


@then("no header line should be longer than 998 characters")
def header_lines_short(captured):
    head = captured.raw.split(b"\r\n\r\n", 1)[0]
    assert max(len(line) for line in head.split(b"\r\n")) <= 998


@then(parsers.parse('the send should be rejected with an error that mentions "{text}"'))
def rejected_with(outcome, text):
    assert text in str(outcome.get("error"))


@then("no email should have been sent")
def nothing_sent(captured):
    assert captured.sent == []


@given(parsers.parse('the server refuses the recipient "{addr}" with {code:d} "{text}"'))
def server_refuses(captured, addr, code, text):
    captured.refused[addr] = (code, text)


@when(parsers.parse('I send an email to "{first}" and "{second}"'))
def send_to_two(client, captured, outcome, first, second):
    _send(client, outcome, to=[first, second])


@then(parsers.parse('the error should mention "{text}"'))
def error_mentions(outcome, text):
    assert "error" in outcome, "inget fel kastades"
    assert text in str(outcome["error"])


@then(parsers.parse('the error should say that the email reached "{addr}"'))
def error_lists_delivered(outcome, addr):
    err = outcome["error"]
    assert err.delivered == [addr]
    assert addr in str(err)
