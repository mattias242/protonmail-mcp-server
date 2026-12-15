"""BDD: verktygen tar en lista med upp till 100 UID:n och svarar per UID."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.labels import add_label, flag_email, remove_label
from protonmail_mcp.tools.manage import delete_email, mark_email_read, move_email

from .conftest import run_tool, uid_list

scenarios("feat_etiketter_bulk.feature")


@when(parsers.parse('I mark the UID list "{uids}" in "{mailbox}" as read'))
def bulk_read(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, mark_email_read(mock_ctx, uid=uid_list(uids), mailbox=mailbox))


@when(parsers.parse('I mark {count:d} UIDs in "{mailbox}" as read'))
def bulk_read_many(mock_ctx, bridge, count, mailbox):
    uids = [str(n) for n in range(1, count + 1)]
    run_tool(bridge, mark_email_read(mock_ctx, uid=uids, mailbox=mailbox))


@when(parsers.parse('I move the UID list "{uids}" from "{mailbox}" to "{target}"'))
def bulk_move(mock_ctx, bridge, uids, mailbox, target):
    run_tool(bridge, move_email(mock_ctx, uid=uid_list(uids), target_mailbox=target, mailbox=mailbox))


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}"'))
def bulk_delete(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox))


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}" permanently'))
def bulk_delete_permanent(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox, permanent=True))


@when(parsers.parse('I add the label "{label}" to the UID list "{uids}" in "{mailbox}"'))
def bulk_add_label(mock_ctx, bridge, label, uids, mailbox):
    run_tool(bridge, add_label(mock_ctx, uid=uid_list(uids), mailbox=mailbox, label=label))


@when(parsers.parse('I remove the label "{label}" from the UID list "{uids}" in "{mailbox}"'))
def bulk_remove_label(mock_ctx, bridge, label, uids, mailbox):
    run_tool(bridge, remove_label(mock_ctx, uid=uid_list(uids), mailbox=mailbox, label=label))


@when(parsers.parse('I star the UID list "{uids}" in "{mailbox}"'))
def bulk_flag(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, flag_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox))
