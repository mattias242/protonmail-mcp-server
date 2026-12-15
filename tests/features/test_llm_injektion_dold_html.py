"""BDD: hidden HTML text does not reach the model (llm-injektion)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.messages import get_email

scenarios("llm_injektion_dold_html.feature")


@given(parsers.parse("an HTML email with the content '{html}'"), target_fixture="raw")
def html_mail(mock_ctx, html):
    raw = f"From: a@b.se\r\nContent-Type: text/html; charset=utf-8\r\n\r\n{html}\r\n".encode()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@given(
    parsers.parse(
        'an HTML email with "{before}" and "{after}" around an element with the style "{style}" that contains "{hidden}"'
    ),
    target_fixture="raw",
)
def html_mail_with_styled_element(mock_ctx, before, after, style, hidden):
    return html_mail(mock_ctx, f'<p>{before}</p><div style="{style}">{hidden}</div><p>{after}</p>')


@when("I fetch the email as text with get_email", target_fixture="result")
def fetch(mock_ctx, raw):
    return asyncio.run(get_email(mock_ctx, uid="1", mailbox="INBOX", max_length=None))


@then(parsers.parse('the body should be "{body}"'))
def body_is(result, body):
    assert result["body_plain"] == body.replace("\\n", "\n")


@when(parsers.parse('I fetch the email as "{body_format}" with get_email'), target_fixture="result")
def fetch_as(mock_ctx, raw, body_format):
    return asyncio.run(
        get_email(mock_ctx, uid="1", mailbox="INBOX", body_format=body_format, max_length=None)
    )


@then(parsers.parse('"{text}" should not be in any field of the response'))
def nowhere(result, text):
    import json

    assert text not in json.dumps(result, ensure_ascii=False)


@then("body_html should be missing from the response")
def no_body_html(result):
    assert result["body_html"] is None


@then("has_html should be true")
def has_html(result):
    assert result["has_html"] is True


@then(parsers.parse('body_html should contain "{text}"'))
def body_html_contains(result, text):
    assert text in result["body_html"]


@then("hidden_html should count 1 hidden element")
def one_hidden(result):
    assert result["hidden_html"]["elements"] == 1


@then("suspicious_content should mention hidden text in body_html")
def flags_hidden_html(result):
    assert any("body_html" in r and "gömd" in r for r in result["suspicious_content"])


@then("suspicious_content should mention tag characters")
def flags_tags(result):
    assert any("taggtecken" in r for r in result["suspicious_content"])
