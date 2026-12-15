"""BDD: get_email_headers has the keys message_id/reply_to like get_email (efterfix-verktyg, K6)."""
import asyncio

from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.tools.messages import get_email_headers

scenarios("efterfix_verktyg_header_nycklar.feature")


@given(parsers.parse(
    'the email with UID "{uid}" in "{mailbox}" has Message-ID "{msgid}" and Reply-To "{reply_to}"'
))
def message_with_headers(mock_ctx, uid, mailbox, msgid, reply_to):
    # The same form as IMAPClient._parse_headers gives: lower case, hyphens kept
    mock_ctx.request_context.lifespan_context.imap.get_message_headers.return_value = {
        "from": "a@ex.se",
        "subject": "Hej",
        "message-id": msgid,
        "reply-to": reply_to,
    }


@when(parsers.parse('I fetch the headers for the email with UID "{uid}" in "{mailbox}"'),
      target_fixture="result")
def fetch_headers(mock_ctx, uid, mailbox):
    return asyncio.run(get_email_headers(mock_ctx, uid=uid, mailbox=mailbox))


@then(parsers.parse('the response should have {key} "{value}"'))
def has_key(result, key, value):
    assert result.get(key) == value


@then("no keys in the response should contain hyphens")
def no_dashes(result):
    assert not [k for k in result if "-" in k]
