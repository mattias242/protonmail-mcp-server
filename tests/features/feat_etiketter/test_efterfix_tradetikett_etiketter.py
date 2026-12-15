"""BDD (efterfix-tradetikett): the label tools answer correctly per UID in hard cases."""
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.labels import add_label, remove_label

from .conftest import run_tool, uid_list

scenarios("efterfix_tradetikett_etiketter.feature")


@given(parsers.parse(
    'Bridge removes the label from UID "{done}" but then refuses UID EXPUNGE with "{text}"'
))
def partial_expunge(bridge, done, text):
    original = bridge.client.uid.side_effect

    async def uid(command, *args):
        if command.upper() == "EXPUNGE":
            bridge.commands.append(("UID EXPUNGE", *args))
            if (bridge.selected, done) in bridge.deleted:
                bridge._detach(bridge.selected, done)
            from tests.feat_etiketter_bridge import _no

            return _no(text)
        return await original(command, *args)

    bridge.client.uid.side_effect = uid


@given(parsers.parse(
    'the email with UID "{uid}" has the folded Message-ID "{mid}" with the comment "{comment}" in "{mailbox}" and in "{label}" with UID "{label_uid}"'
))
def folded_message_id(bridge, uid, mid, comment, mailbox, label, label_uid):
    raw = f"{mid}\r\n {comment}"  # this is how it looks in the email's header
    bridge.put(mailbox, uid, raw)
    bridge.put(label, label_uid, raw)


@given(parsers.parse('the email with UID "{uid}" has the empty Message-ID "{mid}" in "{mailbox}"'))
def blank_message_id(bridge, uid, mid, mailbox):
    bridge.put(mailbox, uid, mid)


@when(parsers.parse('I remove the label "{label}" from the UID list "{uids}" in "{mailbox}"'))
def remove_label_list(mock_ctx, bridge, label, uids, mailbox):
    run_tool(bridge, remove_label(mock_ctx, uid=uid_list(uids), mailbox=mailbox, label=label))


@when(parsers.parse('I add the label "{label}" to UID "{uid}" in "{mailbox}" with the follow-up fix step'))
def add_label_single(mock_ctx, bridge, label, uid, mailbox):
    run_tool(bridge, add_label(mock_ctx, uid=uid, mailbox=mailbox, label=label))


@then(parsers.parse('the error should not mention "{text}"'))
def error_does_not_mention(bridge, text):
    assert bridge.errors and all(text not in e for e in bridge.errors), bridge.errors


def _doc(tool: str) -> str:
    from protonmail_mcp.tools import labels

    return " ".join(getattr(labels, tool).__doc__.split())


@then(parsers.parse('the description of "{tool}" should mention "{text}"'))
def doc_mentions(tool, text):
    assert text in _doc(tool)


@then(parsers.parse('the description of "{tool}" should not mention "{text}"'))
def doc_does_not_mention(tool, text):
    assert text not in _doc(tool)
