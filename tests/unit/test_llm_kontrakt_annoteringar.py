"""Unit tests: every tool is classified according to an explicit table (llm-kontrakt).

The table is the reference. A new tool that is not listed here makes the test fail,
so that whoever adds it has to decide how it is classified.

Columns: (readOnlyHint, destructiveHint, idempotentHint, openWorldHint)
- Reading tools: read-only, not destructive, idempotent, closed world.
  check_new_emails and wait_for_new_email change nothing in the mailbox (BODY.PEEK);
  they only move the server's own high-water mark for "since the previous call".
- get_attachment changes nothing in the mailbox but writes (with save=True) a new
  file in the attachment directory. It never overwrites anything (a name clash gives
  "name (1)"), so it is not destructive, but not read-only or
  idempotent either.
- Flags (read/unread, star, add a label) are idempotent: the same
  call again changes nothing more.
- Destructive: what deletes, moves, replaces or removes (labels,
  folders, names, drafts). remove_label is idempotent (the second time the
  label is not there, nothing more changes); move/delete are not marked idempotent
  since a repetition is not a harmless no-op to rely on.
- Sending (send_email, reply_to_email, forward_email, send_draft) reaches the outside world
  and cannot be undone: open world and destructive. send_draft also
  removes the draft.
- Drafts that are created are added to Drafts; nothing is sent or overwritten.
"""
import inspect

import pytest

from protonmail_mcp.server import mcp, register_tools
from tests.llm_kontrakt_support import client_session
from tests import sdk_support as sdk

READ = (True, False, True, False)
MARK = (False, False, True, False)
ADD = (False, False, False, False)
DESTRUCTIVE = (False, True, False, False)
SEND = (False, True, False, True)

EXPECTED = {
    "list_mailboxes": READ,
    "get_mailbox_status": READ,
    "list_emails": READ,
    "get_email": READ,
    "get_email_headers": READ,
    "search_emails": READ,
    "get_thread": READ,
    "check_new_emails": READ,
    "wait_for_new_email": READ,
    "get_attachment": ADD,
    "mark_email_read": MARK,
    "mark_email_unread": MARK,
    "flag_email": MARK,
    "unflag_email": MARK,
    "add_label": MARK,
    "remove_label": (False, True, True, False),
    "move_email": DESTRUCTIVE,
    "delete_email": DESTRUCTIVE,
    "create_folder": ADD,
    "delete_folder": DESTRUCTIVE,
    "rename_folder": DESTRUCTIVE,
    "create_draft": ADD,
    "create_reply_draft": ADD,
    "create_forward_draft": ADD,
    "update_draft": DESTRUCTIVE,
    "send_draft": SEND,
    "send_email": SEND,
    "reply_to_email": SEND,
    "forward_email": SEND,
}


@pytest.fixture
async def tools(monkeypatch):
    async with client_session(monkeypatch) as session:
        return {t.name: t for t in (await session.list_tools()).tools}


async def test_every_tool_is_classified_in_the_table(tools):
    assert set(tools) == set(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
async def test_tool_hints_follow_the_table(tools, name):
    ann = tools[name].annotations
    assert ann is not None, f"{name} saknar annotations"
    hints = sdk.wire(ann)
    actual = tuple(hints.get(k) for k in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"))
    assert actual == EXPECTED[name]


@pytest.mark.parametrize("name", sorted(EXPECTED))
async def test_tool_has_a_title(tools, name):
    tool = tools[name]
    assert tool.title and tool.title.strip()
    assert tool.annotations.title == tool.title


async def test_titles_are_unique(tools):
    titles = [t.title for t in tools.values()]
    assert len(titles) == len(set(titles))


def test_register_helper_requires_explicit_classification():
    from protonmail_mcp.tools import tool

    with pytest.raises(TypeError):
        tool("Utan klassning")  # all four classifications must be given


def test_register_helper_returns_the_function_unchanged():
    from protonmail_mcp.tools import messages

    register_tools()
    # The tests call the tool functions directly; the decorator does not replace them
    assert not hasattr(messages.get_email, "__wrapped__")
    assert inspect.unwrap(sdk.get_tool(mcp, "get_email").fn) is messages.get_email
