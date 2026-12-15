"""BDD-tester för att radera ett meddelande."""
import asyncio

from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.tools.manage import delete_email

scenarios("delete_message.feature")


@given("I am connected to the IMAP server", target_fixture="mock_ctx")
def connected_imap(mock_ctx):
    return mock_ctx


@given(parsers.parse('message with UID "{uid}" exists in INBOX'))
def message_exists(mock_ctx, uid):
    mock_ctx.request_context.lifespan_context.imap.delete_message.return_value = True


@when(
    parsers.parse('I call delete_email with uid "{uid}"'), target_fixture="result"
)
def call_delete_email(mock_ctx, uid):
    return asyncio.run(delete_email(mock_ctx, uid=uid, mailbox="INBOX"))


@then("the deletion should have succeeded")
def delete_succeeded(result):
    assert result is True


@then(parsers.parse('the IMAP client should have called delete_message with UID "{uid}" without permanent deletion'))
def imap_called_with_uid(mock_ctx, uid):
    mock_ctx.request_context.lifespan_context.imap.delete_message.assert_called_once_with(
        "INBOX", uid, permanent=False
    )
