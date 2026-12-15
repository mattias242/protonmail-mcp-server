"""BDD: permanent deletion when Bridge refuses but deletes anyway (L2), and orphaned drafts (L3)."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.manage import delete_email

from .conftest import run_tool, uid_list

scenarios("efterfix_live_radering.feature")


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}" permanently'))
def delete_list(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox, permanent=True))


@when(parsers.parse('I delete the email with UID "{uid}" in "{mailbox}" permanently'))
def delete_one(mock_ctx, bridge, uid, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid, mailbox=mailbox, permanent=True))
