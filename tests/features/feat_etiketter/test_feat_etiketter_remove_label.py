"""BDD: remove_label removes only the label, with UID EXPUNGE in the label's view."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.labels import remove_label

from .conftest import run_tool

scenarios("feat_etiketter_remove_label.feature")


@when(parsers.parse('I remove the label "{label}" from UID "{uid}" in "{mailbox}"'))
def do_remove_label(mock_ctx, bridge, label, uid, mailbox):
    run_tool(bridge, remove_label(mock_ctx, uid=uid, mailbox=mailbox, label=label))
