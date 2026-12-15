"""BDD tests: large search results are fetched in parts and max_results has a cap (fix-sok, N2)."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pytest_bdd import scenarios, given, when, then, parsers

from tests.sdk_support import ToolError

from protonmail_mcp.server import mcp
from tests import sdk_support as sdk
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.tools import search  # noqa: F401 — registrerar verktyget
from tests.fix_sok_fakebox import imap_mock

scenarios("fix_sok_stora_svar.feature")


def _messages(result):
    return result["messages"] if isinstance(result, dict) else result


@pytest.fixture
def imap(mock_ctx, monkeypatch):
    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    from protonmail_mcp.config import Settings
    client = IMAPClient(Settings(_env_file=None))
    client._client = imap_mock()
    client._client.select = AsyncMock(return_value=SimpleNamespace(result="OK", lines=[b"450 EXISTS"]))
    mock_ctx.request_context.lifespan_context.imap = client
    return client


def _fetch_response(message_set, _parts, **_kwargs):
    lines = []
    for seq in message_set.split(","):
        lines += [
            f"{seq} FETCH (UID {int(seq) * 10} FLAGS () BODY[HEADER.FIELDS (DATE FROM SUBJECT)] {{20}}".encode(),
            bytearray(f"Subject: Brev {seq}\r\n\r\n".encode()),
            b")",
        ]
    return SimpleNamespace(result="OK", lines=lines)


@given(parsers.parse("a search matches {count:d} emails"))
def many_hits(imap, count):
    seqnums = " ".join(str(n) for n in range(1, count + 1))
    imap._client.search = AsyncMock(return_value=SimpleNamespace(result="OK", lines=[seqnums.encode()]))
    imap._client.fetch = AsyncMock(side_effect=_fetch_response)


@when(parsers.parse('I search for the subject "{subject}" with max_results {n:d}'), target_fixture="hits")
def search_with_max(imap, subject, n):
    # With a subject all 450 candidates are compared locally, so the metadata for all of them
    # is fetched — without a subject only the max_results newest would be fetched (T1).
    # _FETCH_CHUNK_SIZE is used as it is in imap_client.
    return _messages(asyncio.run(imap.search_messages("INBOX", subject=subject, max_results=n)))


@then(parsers.parse("the metadata should have been fetched with at least {n:d} FETCH commands"))
def several_fetches(imap, n):
    assert imap._client.fetch.await_count >= n


@then(parsers.parse("I should get the {n:d} newest hits"))
def newest(hits, n):
    assert len(hits) == n
    assert hits[0]["uid"] == "4500"
    assert hits[-1]["uid"] == str((450 - n + 1) * 10)


@then(parsers.parse("no FETCH command should have covered more than {n:d} emails"))
def chunked(imap, n):
    sizes = [len(c.args[0].split(",")) for c in imap._client.fetch.call_args_list]
    assert sizes and max(sizes) <= n


@when("I read the schema for search_emails", target_fixture="prop")
def schema():
    return sdk.get_tool(mcp, "search_emails").parameters["properties"]["max_results"]


@then("max_results should have the default 50 and be limited to 1–200")
def bounded(prop):
    assert prop["default"] == 50
    assert prop["minimum"] == 1
    assert prop["maximum"] == 200


@when(parsers.parse("I call search_emails with max_results {n:d}"), target_fixture="outcome")
def call_tool(mock_ctx, n):
    tool = sdk.get_tool(mcp, "search_emails")
    try:
        return {"result": asyncio.run(tool.run({"max_results": n}, context=mock_ctx)), "error": None}
    except ToolError as e:
        return {"result": None, "error": e}


@then("the call should be rejected without anything being fetched")
def rejected(outcome, imap):
    assert outcome["error"] is not None
    imap._client.fetch.assert_not_called()
