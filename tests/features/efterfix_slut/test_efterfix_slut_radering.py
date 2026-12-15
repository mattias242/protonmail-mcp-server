"""BDD: Code=2501 on permanent deletion — a check in All Mail for every email in the batch (G5K-1)."""
from pytest_bdd import given, parsers, scenarios, when

from protonmail_mcp.tools.manage import delete_email

from .conftest import run_tool, uid_list

scenarios("efterfix_slut_radering.feature")


@given(parsers.parse('the email "{mid}" is already deleted in Proton but still shows in Bridge'))
def phantom(bridge, mid):
    bridge.phantoms.add(mid)


@given(parsers.parse(
    'Bridge answers NO with Code=2501 to permanent deletion in "{mailbox}" and aborts the batch'
))
def no_then_vanish(bridge, mailbox):
    bridge.no_then_vanish[mailbox] = [1, 1]


@given("Bridge refuses searches")
def refuse_search(bridge):
    bridge.refuse["SEARCH"] = "SEARCH nekad"


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}" permanently'))
def delete_list(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox, permanent=True))


@when(parsers.parse('I delete the email with UID "{uid}" in "{mailbox}" permanently'))
def delete_one(mock_ctx, bridge, uid, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid, mailbox=mailbox, permanent=True))
