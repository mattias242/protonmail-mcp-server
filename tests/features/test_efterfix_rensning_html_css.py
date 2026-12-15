"""BDD: inline styles are interpreted as in a browser (efterfix-rensning, F8c/F8d)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.messages import get_email

scenarios("efterfix_rensning_html_css.feature")


@given(
    parsers.parse('an HTML email with "{before}" and an element with the style "{style}" that contains "{text}"'),
    target_fixture="raw",
)
def html_mail(mock_ctx, before, style, text):
    html = f'<p>{before}</p><span style="{style}">{text}</span>'
    raw = f"From: a@b.se\r\nContent-Type: text/html; charset=utf-8\r\n\r\n{html}\r\n".encode()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@when("I fetch the email as text with get_email", target_fixture="result")
def fetch(mock_ctx, raw):
    return asyncio.run(get_email(mock_ctx, uid="1", mailbox="INBOX", max_length=None))


@then(parsers.parse('the body should be "{text}"'))
def body_is(result, text):
    assert result["body_plain"] == text.replace("\\n", "\n")
