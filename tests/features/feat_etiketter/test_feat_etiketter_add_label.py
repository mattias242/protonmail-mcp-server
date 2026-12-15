"""BDD: add_label adds a label with UID COPY and the email stays."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.labels import add_label

from .conftest import run_tool

scenarios("feat_etiketter_add_label.feature")


@when(parsers.parse('I add the label "{label}" to UID "{uid}" in "{mailbox}"'))
def do_add_label(mock_ctx, bridge, label, uid, mailbox):
    run_tool(bridge, add_label(mock_ctx, uid=uid, mailbox=mailbox, label=label))
