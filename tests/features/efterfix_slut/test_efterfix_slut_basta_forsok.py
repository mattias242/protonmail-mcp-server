"""BDD: best-effort steps catch timeouts and disconnections and report them (G5K-5)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.labels import unflag_email
from protonmail_mcp.tools.manage import delete_email

from .conftest import run_tool, uid_list

scenarios("efterfix_slut_basta_forsok.feature")


@given(parsers.parse('the email "{mid}" is starred with UID "{uid}" in "{mailbox}" and UID "{suid}" in Starred'))
def starred_mail(bridge, mid, uid, mailbox, suid):
    bridge.put_mail(mailbox, uid, mid, flags=("\\Flagged",))
    bridge.put("Starred", suid, mid)


@given(parsers.parse('Bridge does not answer searches in "{view}"'))
def search_hangs(bridge, view):
    real = bridge.client.search.side_effect

    async def search(*args, **kwargs):
        if bridge.selected == view:
            raise asyncio.TimeoutError()
        return await real(*args, **kwargs)

    bridge.client.search.side_effect = search


@given(parsers.parse(
    'Bridge answers NO with Code=2501 to permanent deletion in "{mailbox}" and aborts the batch'
))
def no_then_vanish(bridge, mailbox):
    bridge.no_then_vanish[mailbox] = [1, 1]


@when(parsers.parse('I remove the star from UID "{uid}" in "{mailbox}"'))
def unflag(mock_ctx, bridge, uid, mailbox):
    run_tool(bridge, unflag_email(mock_ctx, uid=uid, mailbox=mailbox))


@when(parsers.parse('I delete the UID list "{uids}" in "{mailbox}" permanently'))
def delete_list(mock_ctx, bridge, uids, mailbox):
    run_tool(bridge, delete_email(mock_ctx, uid=uid_list(uids), mailbox=mailbox, permanent=True))


@then(parsers.parse('the email "{mid}" should not be starred'))
def not_flagged(bridge, mid):
    assert "\\Flagged" not in bridge.messages[mid]["flags"]
