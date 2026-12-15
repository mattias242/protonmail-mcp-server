"""BDD: NO/BAD on LIST and FETCH give an error with Bridge's text (F3/K3)."""
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.mailboxes import list_mailboxes
from protonmail_mcp.tools.messages import list_emails

from .conftest import install_bodies, run_tool

scenarios("efterfix_imap_serverfel.feature")


@given(parsers.parse('Bridge refuses {command} with "{text}"'))
def bridge_refuses(bridge, command, text):
    install_bodies(bridge)
    bridge.refuse[command] = text


@when("I list the mailboxes")
def list_folders(mock_ctx, bridge):
    run_tool(bridge, list_mailboxes(mock_ctx))


@when(parsers.parse('I list the emails in "{mailbox}"'))
def list_mails(mock_ctx, bridge, mailbox):
    run_tool(bridge, list_emails(mock_ctx, mailbox=mailbox))


@then("the error should not claim that the email is missing")
def not_claimed_missing(bridge):
    assert "Inget meddelande" not in bridge.errors[0], bridge.errors[0]
