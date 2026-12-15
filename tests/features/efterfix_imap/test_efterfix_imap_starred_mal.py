"""BDD: move_email rejects Starred as a target (S2)."""
from pytest_bdd import parsers, scenarios, when

from protonmail_mcp.tools.manage import move_email

from .conftest import run_tool

scenarios("efterfix_imap_starred_mal.feature")


@when(parsers.parse('I move the email with UID "{uid}" from "{source}" to "{target}"'))
def move(mock_ctx, bridge, uid, source, target):
    run_tool(bridge, move_email(mock_ctx, uid=uid, target_mailbox=target, mailbox=source))
