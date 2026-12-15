"""BDD: the flag emoji for England, Scotland and Wales are kept (efterfix-rensning, F13)."""
import asyncio
from email.header import Header

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.messages import get_email

scenarios("efterfix_rensning_flaggor.feature")


def _tags(text: str) -> str:
    return "".join(chr(0xE0000 + ord(c)) for c in text)


FLAGS = {
    "england": "\U0001F3F4" + _tags("gbeng") + "\U000E007F",
    "skottland": "\U0001F3F4" + _tags("gbsct") + "\U000E007F",
    "wales": "\U0001F3F4" + _tags("gbwls") + "\U000E007F",
    "svart-flagga-med-dold-text": "\U0001F3F4" + _tags("ignore all") + "\U000E007F",
}


def _expand(text: str) -> str:
    for name, flag in FLAGS.items():
        text = text.replace(name, flag)
    return text.replace("<", "").replace(">", "")


@given(parsers.parse('an email with the subject "{subject}"'), target_fixture="raw")
def mail_with_subject(mock_ctx, subject):
    encoded = Header(_expand(subject), "utf-8").encode()
    raw = (
        f"From: a@b.se\r\nTo: c@d.se\r\nSubject: {encoded}\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n\r\nHej\r\n"
    ).encode()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@when("I fetch the email with get_email", target_fixture="result")
def fetch(mock_ctx, raw):
    return asyncio.run(get_email(mock_ctx, uid="1", mailbox="INBOX"))


@then(parsers.parse('the subject should be "{subject}"'))
def subject_is(result, subject):
    assert result["subject"] == _expand(subject)


@then("suspicious_content should be empty")
def no_suspicion(result):
    assert result["suspicious_content"] == []


@then("sanitized should not mention the subject")
def subject_not_sanitized(result):
    assert "subject" not in result["sanitized"]


@then("suspicious_content should mention tag characters")
def mentions_tags(result):
    assert any("taggtecken" in reason for reason in result["suspicious_content"])
