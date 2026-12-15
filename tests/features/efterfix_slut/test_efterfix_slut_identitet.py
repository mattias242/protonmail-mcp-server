"""BDD: the identity X-Pm-Internal-Id in move/delete (the L7 check) and remove_label (G5K-2)."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.labels import remove_label
from protonmail_mcp.tools.manage import delete_email

from .conftest import run_tool, uid_list

scenarios("efterfix_slut_identitet.feature")


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}"'))
def delete_list(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox))


@when(parsers.parse('I delete the email with UID "{uid}" in "{mailbox}"'))
def delete_one(mock_ctx, bridge, uid, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid, mailbox=mailbox))


@when(parsers.parse('I remove the label "{label}" from UID "{uid}" in "{mailbox}"'))
def unlabel(mock_ctx, bridge, label, uid, mailbox):
    bridge.add_label(f"Labels/{label}")
    run_tool(bridge, remove_label(mock_ctx, uid=uid, mailbox=mailbox, label=label))
