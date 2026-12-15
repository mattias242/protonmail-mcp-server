"""Read-only integration tests for the contracts from the bug phase (efterfix-verktyg).

Only LIST, STATUS, SELECT, SEARCH and FETCH (BODY.PEEK/FLAGS) — no test
here changes flags, moves, deletes, creates folders or sends email.

Run: uv run pytest tests/integration/test_efterfix_verktyg_las.py -m integration
"""
import re
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from protonmail_mcp.tools.messages import get_email_headers

pytestmark = [pytest.mark.integration]

# A unique name that certainly does not exist. Only reading: SELECT/STATUS on it creates nothing.
MISSING = f"Folders/efterfix-finns-inte-{uuid.uuid4().hex[:12]}"
_SWEDISH_WORD_RE = re.compile(r"\w*[åäöÅÄÖ]\w*")


async def test_select_of_missing_mailbox_raises(imap_client):
    """K6: SELECT of a mailbox that does not exist gives an error, not an empty list."""
    with pytest.raises(ValueError, match="finns inte"):
        await imap_client.list_messages(MISSING, page=1, page_size=1)


async def test_client_recovers_after_failed_select(imap_client):
    """After a failed SELECT the connection is discarded; the next read still works."""
    with pytest.raises(ValueError):
        await imap_client.list_messages(MISSING, page=1, page_size=1)
    result = await imap_client.list_messages("INBOX", page=1, page_size=1)
    assert set(result) >= {"messages", "total"}


async def test_status_of_missing_mailbox_raises(imap_client):
    """A STATUS that Bridge answers NO to gives an error, not {messages: 0, unseen: 0}."""
    with pytest.raises(ValueError, match="finns inte"):
        await imap_client.get_mailbox_status(MISSING)


async def test_list_mailboxes_entries_have_contract_keys(imap_client):
    """Every mailbox has name, type, selectable and special_use."""
    mailboxes = await imap_client.list_mailboxes()
    assert mailboxes
    for mb in mailboxes:
        assert {"name", "type", "selectable", "special_use"} <= set(mb), mb
        assert isinstance(mb["selectable"], bool)
    inbox = [mb for mb in mailboxes if mb["name"].upper() == "INBOX"]
    assert inbox and inbox[0]["selectable"] is True


async def test_search_with_swedish_characters_finds_known_subject(imap_client):
    """A word with åäö from a subject in INBOX gives a hit on exactly that email."""
    known = None
    for page in (1, 2, 3):
        listing = await imap_client.list_messages("INBOX", page=page, page_size=100)
        for msg in listing["messages"]:
            words = [w for w in _SWEDISH_WORD_RE.findall(msg.get("subject") or "") if len(w) >= 3]
            if words:
                known = (msg["uid"], max(words, key=len))
                break
        if known or not listing["has_more"]:
            break
    if known is None:
        pytest.skip("Inget av de nyaste breven i INBOX har ett ämne med åäö")
    uid, word = known

    result = await imap_client.search_messages("INBOX", subject=word, max_results=1000)

    hits = result["messages"]
    assert hits, f"ingen träff för ett ord som finns i ämnet på UID {uid}"
    assert uid in [h["uid"] for h in hits]
    assert all(word.casefold() in (h.get("subject") or "").casefold() for h in hits)


async def test_get_email_headers_uses_underscore_keys(imap_client):
    """K6 (the tool layer): headers have message_id/reply_to like get_email."""
    listing = await imap_client.list_messages("INBOX", page=1, page_size=1)
    if not listing["messages"]:
        pytest.skip("INBOX är tom")
    uid = listing["messages"][0]["uid"]
    ctx = MagicMock()
    ctx.request_context.lifespan_context = SimpleNamespace(imap=imap_client, smtp=None)

    headers = await get_email_headers(ctx, uid=uid, mailbox="INBOX")

    assert headers["mailbox"] == "INBOX"
    assert not [k for k in headers if "-" in k]
    assert "message_id" in headers
