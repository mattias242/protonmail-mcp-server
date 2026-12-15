"""BDD steps for fix_svar_svar.feature and fix_svar_vidarebefordra.feature.

The tools run against the real SMTPClient; only the IMAP fetch and
aiosmtplib are fakes, so the steps check what would have gone out on the wire.
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from email.message import EmailMessage

from protonmail_mcp.tools.reply import forward_email, reply_to_email
from tests.fix_svar_support import capture_smtp, header_addresses, make_client

scenarios("fix_svar_svar.feature", "fix_svar_vidarebefordra.feature")

PDF_BYTES = b"%PDF-1.4 fejkad faktura \x00\x01\x02"


def _split(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@pytest.fixture
def captured():
    with capture_smtp() as c:
        yield c


@pytest.fixture
def mailbox():
    """(mailbox, uid) -> raw message."""
    return {}


@pytest.fixture
def outcome():
    return {}


@given(parsers.parse('my account is "{account}"'), target_fixture="ctx")
def account_ctx(account, mailbox):
    ctx = MagicMock()
    app = ctx.request_context.lifespan_context
    app.imap = AsyncMock()

    async def get_message(folder, uid):
        return mailbox.get((folder, uid))

    app.imap.get_message.side_effect = get_message
    app.smtp = make_client(account)
    return ctx


@given(parsers.parse('an email with UID "{uid}" from "{sender}" with the subject "{subject}"'))
def simple_message(mailbox, uid, sender, subject):
    mailbox[("INBOX", uid)] = (
        f"From: {sender}\r\n"
        "To: me@proton.me\r\n"
        f"Subject: {subject}\r\n"
        "Date: Mon, 12 Oct 2026 09:30:00 +0200\r\n"
        f"Message-ID: <orig-{uid}@example.se>\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        "\r\n"
        "Originaltext\r\n"
    ).encode("utf-8")


def _store(mailbox, folder, uid, docstring):
    """Put a message in the fake's mailbox. The docstring is the headers,
    possibly followed by an empty line and the body."""
    head, _, body = docstring.strip().partition("\n\n")
    head = "\r\n".join(line.strip() for line in head.splitlines())
    body = "\r\n".join(body.splitlines()) if body else "Originaltext"
    mailbox[(folder, uid)] = (
        f"{head}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{body}\r\n"
    ).encode("utf-8")


@given(parsers.re(r'an email with UID "(?P<uid>[^"]+)" with the following (?:headers|content):'))
def message_with_headers(mailbox, uid, docstring):
    _store(mailbox, "INBOX", uid, docstring)


@given(parsers.parse('an email with UID "{uid}" in the mailbox "{folder}" with the following headers:'))
def message_in_folder(mailbox, uid, folder, docstring):
    _store(mailbox, folder, uid, docstring)


def _run(outcome, coro):
    try:
        outcome["result"] = asyncio.run(coro)
    except Exception as exc:  # noqa: BLE001 — scenariot granskar felet
        outcome["error"] = exc


@when(parsers.re(r'I reply to the email with UID "(?P<uid>[^"]+)" with the text "(?P<text>[^"]*)"'))
def reply(ctx, captured, outcome, uid, text):
    _run(outcome, reply_to_email(ctx, mailbox="INBOX", uid=uid, body=text))


@when(parsers.re(r'I reply all to the email with UID "(?P<uid>[^"]+)" with the text "(?P<text>[^"]*)"'))
def reply_all(ctx, captured, outcome, uid, text):
    _run(outcome, reply_to_email(ctx, mailbox="INBOX", uid=uid, body=text, reply_all=True))


@when(
    parsers.re(
        r'I reply(?P<all> all)? to the email with UID "(?P<uid>[^"]+)" in the mailbox "(?P<folder>[^"]+)" with the text "(?P<text>[^"]*)"'
    )
)
def reply_in_folder(ctx, captured, outcome, all, uid, folder, text):
    _run(
        outcome,
        reply_to_email(ctx, uid=uid, body=text, mailbox=folder, reply_all=bool(all)),
    )


@when(
    parsers.parse(
        'I reply to the email with UID "{uid}" with a copy to "{cc}" and a blind copy to "{bcc}"'
    )
)
def reply_with_cc_bcc(ctx, captured, outcome, uid, cc, bcc):
    _run(outcome, reply_to_email(ctx, mailbox="INBOX", uid=uid, body="Se kopia", cc=cc, bcc=bcc))


def _sent(captured, outcome):
    assert "error" not in outcome, outcome.get("error")
    return captured.parsed


@then(parsers.parse('the reply should go to "{addrs}"'))
def reply_goes_to(captured, outcome, addrs):
    assert [a for _, a in header_addresses(_sent(captured, outcome), "To")] == _split(addrs)


@then(parsers.parse('the reply should have a copy to "{addrs}"'))
def reply_cc(captured, outcome, addrs):
    assert [a for _, a in header_addresses(_sent(captured, outcome), "Cc")] == _split(addrs)


@then("the reply should have no copy")
def reply_no_cc(captured, outcome):
    assert _sent(captured, outcome)["Cc"] is None


@then(parsers.parse('the reply should lack the header "{name}"'))
def reply_lacks_header(captured, outcome, name):
    assert name not in _sent(captured, outcome)


@then(parsers.parse('the recipient "{addr}" should be called "{name}" in the reply'))
def reply_recipient_name(captured, outcome, addr, name):
    assert (name, addr) in header_addresses(_sent(captured, outcome), "To")


@then(parsers.parse('the SMTP recipients should be "{addrs}"'))
def reply_rcpt(captured, outcome, addrs):
    _sent(captured, outcome)
    assert captured.recipients == _split(addrs)


def _plain_body(captured, outcome) -> str:
    return _sent(captured, outcome).get_body(("plain",)).get_content()


@then(parsers.parse('the reply\'s body should start with "{text}"'))
def body_starts(captured, outcome, text):
    assert _plain_body(captured, outcome).startswith(text)


@then(parsers.parse('the reply\'s body should contain "{text}"'))
def body_contains(captured, outcome, text):
    assert text in _plain_body(captured, outcome)


@then(parsers.parse('the reply\'s subject should be "{subject}"'))
def reply_subject(captured, outcome, subject):
    assert "error" not in outcome, outcome.get("error")
    assert str(captured.parsed["Subject"]) == subject


@then(parsers.re('the reply\'s (?P<header>[A-Z][A-Za-z-]+) should be \\"(?P<value>[^\\"]*)\\"'))
def reply_header(captured, outcome, header, value):
    assert "error" not in outcome, outcome.get("error")
    assert " ".join(str(captured.parsed[header]).split()) == value


# --- Vidarebefordran ---------------------------------------------------


def _original(uid: str, subject: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = "Anna <anna@example.se>"
    msg["To"] = "me@proton.me"
    msg["Subject"] = subject
    msg["Date"] = "Mon, 12 Oct 2026 09:30:00 +0200"
    msg["Message-ID"] = f"<orig-{uid}@example.se>"
    return msg


@given(parsers.parse('a newsletter with UID "{uid}" that only has the HTML content "{html}"'))
def html_only_message(mailbox, uid, html):
    msg = _original(uid, "Nyhetsbrev")
    msg.set_content(f"<html><body>{html}</body></html>", subtype="html")
    mailbox[("INBOX", uid)] = msg.as_bytes()


@given(parsers.parse('an email with UID "{uid}" with the attachment "{filename}" of the type "{ctype}"'))
def message_with_attachment(mailbox, uid, filename, ctype):
    msg = _original(uid, "Faktura")
    msg.set_content("Fakturan bifogas.")
    maintype, subtype = ctype.split("/")
    msg.add_attachment(PDF_BYTES, maintype=maintype, subtype=subtype, filename=filename)
    mailbox[("INBOX", uid)] = msg.as_bytes()


@when(
    parsers.re(
        r'I forward the email with UID "(?P<uid>[^"]+)" to "(?P<to>[^"]+)" with the text "(?P<text>[^"]*)"'
    )
)
def forward(ctx, captured, outcome, uid, to, text):
    _run(outcome, forward_email(ctx, mailbox="INBOX", uid=uid, to=to, body=text))


@when(
    parsers.parse(
        'I forward the email with UID "{uid}" to "{to}" with a copy to "{cc}" and a blind copy to "{bcc}"'
    )
)
def forward_cc_bcc(ctx, captured, outcome, uid, to, cc, bcc):
    _run(outcome, forward_email(ctx, mailbox="INBOX", uid=uid, to=to, cc=cc, bcc=bcc))


@then(parsers.parse('the forwarded text should contain "{text}"'))
def forwarded_text(captured, outcome, text):
    assert text in _plain_body(captured, outcome)


@then(parsers.parse('the forwarded HTML version should contain "{text}"'))
def forwarded_html(captured, outcome, text):
    html_part = _sent(captured, outcome).get_body(("html",))
    assert html_part is not None, "ingen HTML-del"
    assert text in html_part.get_content()


@then(
    parsers.parse(
        'the forwarded email should have the attachment "{filename}" of the type "{ctype}" with the same content'
    )
)
def forwarded_attachment(captured, outcome, filename, ctype):
    attachments = list(_sent(captured, outcome).iter_attachments())
    found = [(a.get_filename(), a.get_content_type(), a.get_content()) for a in attachments]
    assert (filename, ctype, PDF_BYTES) in found
