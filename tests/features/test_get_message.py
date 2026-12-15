"""BDD-tester för att hämta ett meddelande med UID."""
import asyncio

from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.tools.messages import get_email

scenarios("get_message.feature")


@given("I am connected to the IMAP server", target_fixture="mock_ctx")
def connected_imap(mock_ctx):
    return mock_ctx


@given(parsers.parse('a message with UID "{uid}" exists in INBOX'))
def message_exists(mock_ctx, uid, sample_raw_email):
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = (
        sample_raw_email
    )


@when(parsers.parse('I call get_email with uid "{uid}"'), target_fixture="result")
def call_get_email(mock_ctx, uid):
    return asyncio.run(get_email(mock_ctx, uid=uid, mailbox="INBOX"))


@then(parsers.parse('the result should contain the subject line "{subject}"'))
def result_has_subject(result, subject):
    assert result is not None
    assert result["subject"] == subject


@then(parsers.parse('the result should contain the sender "{from_addr}"'))
def result_has_from(result, from_addr):
    assert result["from"] == from_addr


@then(parsers.parse('the result should contain the body "{body_text}"'))
def result_has_body(result, body_text):
    assert body_text in result["body_plain"]
