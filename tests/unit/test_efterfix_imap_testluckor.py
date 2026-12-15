"""Tests for points the review showed were untested (gransk-tackning G3, T1).

- G3: hits in the locally checked window must not be counted again when
  the server searches among older emails, and has_more must be true when older
  server hits could not be checked in time.
- T1: the actual value of _FETCH_CHUNK_SIZE protects against RecursionError in
  aioimaplib (~3000 emails in one response) and was not tested.
"""
import pytest

from protonmail_mcp import imap_client
from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from tests.fix_sok_fakebox import FakeMailbox, imap_mock


def test_fetch_chunk_size_stays_below_recursion_limit():
    assert 1 <= imap_client._FETCH_CHUNK_SIZE <= 200


@pytest.fixture
def client():
    imap = IMAPClient(Settings(username="u", password="p", _env_file=None))
    imap._client = imap_mock()
    return imap


async def test_hits_in_window_are_not_counted_twice(client):
    box = FakeMailbox()
    box.add(1, "Hit gammal")                      # seq 1, outside the window
    box.fill(imap_client._LOCAL_SCAN_LIMIT + 3)   # seq 2 … 1004
    box.add(9999, "Hit ny")                       # seq 1005, in the window
    box.install(client)
    result = await client.search_messages("INBOX", subject="Hit", max_results=10)
    uids = [m["uid"] for m in result["messages"]]
    assert uids == ["9999", "1"]
    assert result["total"] == 2
    assert result["has_more"] is False


async def test_unchecked_older_hits_give_has_more(client, monkeypatch):
    # More older server hits than max_results: the oldest are not checked in time.
    # (has_more then becomes true already from total > max_results; the more flag in
    # _search_result cannot decide the outcome on its own.)
    monkeypatch.setattr(imap_client, "_FETCH_CHUNK_SIZE", 5)
    box = FakeMailbox()
    for i in range(12):
        box.add(100 + i, f"Hit {i}")              # seq 1 … 12, outside the window
    box.fill(imap_client._LOCAL_SCAN_LIMIT)       # the window: no hits
    box.install(client)
    result = await client.search_messages("INBOX", subject="Hit", max_results=3)
    assert result["has_more"] is True
    assert result["complete"] is False
    assert [m["uid"] for m in result["messages"]] == ["111", "110", "109"]
