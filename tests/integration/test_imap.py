"""Integration tests for IMAPClient against a real ProtonMail Bridge."""

import pytest

pytestmark = [pytest.mark.integration]


async def test_connect_disconnect(imap_client):
    """Check that connect/disconnect works without errors."""
    # The imap_client fixture has already connected — if we get here, connect succeeded
    assert imap_client._client is not None
    # disconnect sker i fixturen teardown


async def test_list_mailboxes(imap_client):
    """Check that list_mailboxes returns at least one mailbox (INBOX)."""
    mailboxes = await imap_client.list_mailboxes()
    assert isinstance(mailboxes, list)
    assert len(mailboxes) > 0
    names = [m["name"] for m in mailboxes]
    assert any("INBOX" in n.upper() for n in names)


async def test_list_messages(imap_client):
    """list_messages returns a paged envelope, newest UID first."""
    result = await imap_client.list_messages("INBOX", page=1, page_size=5)
    assert set(result) == {"messages", "total", "page", "pages", "has_more"}
    messages = result["messages"]
    assert len(messages) <= 5
    for msg in messages:
        assert {"uid", "subject", "from", "flags"} <= set(msg)
    uids = [int(m["uid"]) for m in messages]
    assert uids == sorted(uids, reverse=True)


async def test_search_unseen(imap_client):
    """search_messages with unseen=True returns metadata dicts without \\Seen."""
    messages = (await imap_client.search_messages("INBOX", unseen=True))["messages"]
    assert isinstance(messages, list)
    for msg in messages:
        assert msg["uid"].isdigit()
        assert "\\Seen" not in msg["flags"]


async def test_reading_does_not_mark_as_seen(imap_client):
    """Listing and opening an email must not change its flags."""
    listing = await imap_client.list_messages("INBOX", page=1, page_size=1)
    if not listing["messages"]:
        pytest.skip("INBOX är tom")
    uid = listing["messages"][0]["uid"]
    flags_before = listing["messages"][0]["flags"]

    assert await imap_client.get_message("INBOX", uid) is not None

    after = await imap_client.list_messages("INBOX", page=1, page_size=1)
    same = [m for m in after["messages"] if m["uid"] == uid]
    if same:
        assert same[0]["flags"] == flags_before
