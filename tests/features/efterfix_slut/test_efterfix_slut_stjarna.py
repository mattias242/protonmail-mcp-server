"""BDD: unflag_email tar inte bort stjärnan från en tvilling (G5K-3)."""
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.labels import unflag_email

from .conftest import run_tool

scenarios("efterfix_slut_stjarna.feature")


@given(parsers.parse(
    'another email "{name}" with the same Message-ID "{mid}", time and size is starred in "{mailbox}" with UID "{uid}" and in Starred with UID "{suid}"'
))
def starred_twin(bridge, name, mid, mailbox, uid, suid):
    key = bridge.put_twin(mailbox, uid, mid, flags=("\\Flagged",))
    bridge.put("Starred", suid, key)
    bridge.twins[name] = key


@given(parsers.parse('the email "{mid}" is starred with UID "{uid}" in "{mailbox}" and UID "{suid}" in Starred'))
def starred_mail(bridge, mid, uid, mailbox, suid):
    bridge.put_mail(mailbox, uid, mid, flags=("\\Flagged",))
    bridge.put("Starred", suid, mid)


@when(parsers.parse('I remove the star from UID "{uid}" in "{mailbox}"'))
def unflag(mock_ctx, bridge, uid, mailbox):
    run_tool(bridge, unflag_email(mock_ctx, uid=uid, mailbox=mailbox))


@then(parsers.parse('the email "{name}" should be starred'))
def flagged(bridge, name):
    assert "\\Flagged" in bridge.messages[bridge.twins.get(name, name)]["flags"]


@then(parsers.parse('the email "{name}" should not be starred'))
def not_flagged(bridge, name):
    assert "\\Flagged" not in bridge.messages[bridge.twins.get(name, name)]["flags"]
