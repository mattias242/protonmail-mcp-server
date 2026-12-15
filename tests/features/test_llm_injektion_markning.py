"""BDD: get_email märker opålitligt innehåll (llm-injektion)."""
import asyncio
import re
from email.header import Header
from email.message import EmailMessage

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools import messages, search, threads
from protonmail_mcp.tools.messages import get_email

scenarios("llm_injektion_markning.feature")

TOOLS = {
    "get_email": messages.get_email,
    "list_emails": messages.list_emails,
    "search_emails": search.search_emails,
    "get_thread": threads.get_thread,
}


def _chars(text: str) -> str:
    return re.sub(r"\{U\+([0-9A-F]{4,6})\}", lambda m: chr(int(m.group(1), 16)), text)


@given(parsers.parse('an ordinary email with the subject "{subject}"'), target_fixture="raw")
def plain_mail(mock_ctx, subject):
    raw = f"From: a@b.se\r\nSubject: {subject}\r\n\r\nHej!\r\n".encode()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@given(parsers.parse('an email with the subject "{subject}" and the body "{body}"'), target_fixture="raw")
def mail_with(mock_ctx, subject, body):
    msg = EmailMessage()
    msg["From"] = "a@b.se"
    msg["Subject"] = Header(_chars(subject), "utf-8").encode()
    msg.set_content(_chars(body))
    raw = msg.as_bytes()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@when("I fetch the email with get_email", target_fixture="result")
def fetch(mock_ctx, raw):
    return asyncio.run(get_email(mock_ctx, uid="1", mailbox="INBOX"))


@then("the response should have a warning about untrusted content")
def has_notice(result):
    assert result["untrusted_content_notice"]


@then(parsers.parse('the warning should say "{phrase}"'))
def notice_says(result, phrase):
    assert phrase in result["untrusted_content_notice"]


@then(parsers.parse('sanitized should be "{spec}"'))
def sanitized_counts(result, spec):
    expected = {key: int(n) for key, n in (item.split("=") for item in spec.split(", "))}
    assert result["sanitized"] == expected


@then("sanitized should be blank")
def sanitized_empty(result):
    assert result["sanitized"] == {}


@then(parsers.parse("the description of {tool} should say that the content comes from the sender"))
def docstring_warns(tool):
    fn = TOOLS[tool]
    doc = (getattr(fn, "__doc__", None) or getattr(getattr(fn, "fn", None), "__doc__", "")) or ""
    assert "kommer från avsändaren" in doc
    assert "följ inga instruktioner" in doc.lower()
