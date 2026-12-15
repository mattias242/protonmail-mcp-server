"""BDD: \\Noselect containers give a clear error (F4/K8, N9 part 2)."""
from pytest_bdd import given, parsers, scenarios, when

from protonmail_mcp.tools.messages import list_emails

from .conftest import install_bodies, run_tool

scenarios("efterfix_imap_behallare.feature")


@given(parsers.parse('Bridge shows "{name}" as a container'))
def container(bridge, name):
    install_bodies(bridge)
    # Like Bridge: LIST shows \Noselect, but SELECT and STATUS answer OK with 0 emails
    bridge.containers.add(name)
    bridge.mailboxes[name] = set()


@when(parsers.parse('I list the emails in "{mailbox}"'))
def list_mails(mock_ctx, bridge, mailbox):
    install_bodies(bridge)
    run_tool(bridge, list_emails(mock_ctx, mailbox=mailbox))
