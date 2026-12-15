"""BDD: the writing tools require mailbox, since a UID applies per mailbox (efterfix-verktyg, F2)."""
import asyncio

import pytest
from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.server import mcp
from tests import sdk_support as sdk
from protonmail_mcp.tools import manage, messages, search  # noqa: F401  registrerar verktygen

scenarios("efterfix_verktyg_mailbox_kravs.feature")

_IMAP_CALL = {
    "delete_email": "delete_message",
    "move_email": "move_message",
    "mark_email_read": "set_flags",
    "mark_email_unread": "set_flags",
}


def _imap(mock_ctx):
    return mock_ctx.request_context.lifespan_context.imap


def _tool(name):
    return sdk.get_tool(mcp, name)


def _args(verktyg, uid, mailbox=None):
    args = {"uid": uid}
    if verktyg == "move_email":
        args["target_mailbox"] = "Archive"
    if mailbox is not None:
        args["mailbox"] = mailbox
    return args


@given(parsers.parse('INBOX has another email with UID "{uid}"'))
def inbox_has_other(mock_ctx, uid):
    imap = _imap(mock_ctx)
    for call in set(_IMAP_CALL.values()):
        getattr(imap, call).return_value = True


@when(parsers.parse('I call {verktyg} with uid "{uid}" without a mailbox'), target_fixture="outcome")
def call_without_mailbox(mock_ctx, verktyg, uid):
    try:
        return {"result": asyncio.run(_tool(verktyg).run(_args(verktyg, uid), context=mock_ctx))}
    except Exception as exc:  # noqa: BLE001 — scenariot granskar felet
        return {"error": exc}


@when(
    parsers.parse('I call {verktyg} with uid "{uid}" in the mailbox "{mailbox}"'),
    target_fixture="outcome",
)
def call_with_mailbox(mock_ctx, verktyg, uid, mailbox):
    result = asyncio.run(_tool(verktyg).run(_args(verktyg, uid, mailbox), context=mock_ctx))
    return {"result": result, "verktyg": verktyg}


@when(parsers.parse("I read the tool description for {verktyg}"), target_fixture="tool")
def read_tool(verktyg):
    return _tool(verktyg)


@then("the call should be rejected because mailbox is missing")
def rejected(outcome):
    assert "error" in outcome, f"anropet lyckades: {outcome}"
    assert "mailbox" in str(outcome["error"])


@then("no email should have changed")
def nothing_changed(mock_ctx):
    imap = _imap(mock_ctx)
    for call in set(_IMAP_CALL.values()):
        getattr(imap, call).assert_not_called()


@then(parsers.parse('the change should apply to the email with UID "{uid}" in "{mailbox}"'))
def applied_in_mailbox(mock_ctx, outcome, uid, mailbox):
    call = getattr(_imap(mock_ctx), _IMAP_CALL[outcome["verktyg"]])
    call.assert_called_once()
    assert call.call_args.args[:2] == (mailbox, uid)


@then("mailbox should be required without a default")
def mailbox_required(tool):
    assert "mailbox" in tool.parameters["required"]
    assert "default" not in tool.parameters["properties"]["mailbox"]


@then("the description should say that the UID is per mailbox")
def describes_per_mailbox(tool):
    assert "gäller per mapp" in tool.description
    assert "list_emails" in tool.description or "listningen" in tool.description


@then(parsers.parse('mailbox should have the default "{default}"'))
def mailbox_default(tool, default):
    assert tool.parameters["properties"]["mailbox"]["default"] == default
