"""BDD tests for searching unread email."""
import asyncio

from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.tools.search import search_emails

scenarios("search.feature")


@given("I am connected to the IMAP server", target_fixture="mock_ctx")
def connected_imap(mock_ctx):
    return mock_ctx


@given(
    parsers.parse('INBOX contains unread messages with UID "{uid1}" and "{uid2}"'),
    target_fixture="expected_uids",
)
def inbox_has_unseen(mock_ctx, uid1, uid2):
    uids = [uid1, uid2]
    mock_ctx.request_context.lifespan_context.imap.search_messages.return_value = {
        "messages": [{"uid": uid} for uid in uids],
        "total": len(uids), "has_more": False, "complete": True, "note": None,
    }
    return uids


@when("I call search_emails with unseen=true", target_fixture="result")
def call_search_unseen(mock_ctx):
    return asyncio.run(search_emails(mock_ctx, mailbox="INBOX", unseen=True))


@then("the result should be a list of UIDs")
def result_is_uid_list(result):
    assert isinstance(result["messages"], list)
    assert len(result["messages"]) > 0
    for msg in result["messages"]:
        assert isinstance(msg["uid"], str)
        assert msg["uid"].isdigit()


@then(parsers.parse('the list should contain "{uid1}" and "{uid2}"'))
def list_contains_uids(result, uid1, uid2):
    uids = [msg["uid"] for msg in result["messages"]]
    assert uid1 in uids
    assert uid2 in uids
