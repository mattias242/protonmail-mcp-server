"""BDD: cancellations in the watcher's wait and in the APPEND of drafts are not lost (bpo-42130)."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import imap_drafts
from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.imap_idle import MailWatcher

scenarios("efterfix_l7_avbrott_ovriga.feature")

OK = SimpleNamespace(result="OK", lines=[])
LIMIT = 5.0


async def _hang(*_args, **_kwargs):
    await asyncio.Event().wait()


async def _outcome(task: asyncio.Task) -> str:
    done, _ = await asyncio.wait({task}, timeout=LIMIT)
    if not done:
        task.cancel()
        await asyncio.wait({task})
        return "hängde kvar"
    return "avbruten" if task.cancelled() else "kördes vidare"


def _settings():
    return Settings(username="u@example.com", password="pw", imap_port=1, _env_file=None)


@pytest.fixture
def state():
    return {}


@given(parsers.parse('a watcher of "{mailbox}" that has no new emails'))
def watcher(state, mailbox):
    w = MailWatcher(_settings())
    s = w._state(mailbox)
    s.floor, s.watermark, s.uidvalidity = 0, 0, 1
    state["watcher"], state["mailbox"] = w, mailbox


@given(parsers.parse('a client is waiting for new emails in "{mailbox}"'))
def waiting(state, mailbox):
    state["wait_mailbox"] = mailbox


@when("the watcher wakes up without new emails at the same moment as the client cancels")
def wake_and_cancel(state):
    w, mailbox = state["watcher"], state["wait_mailbox"]

    async def scenario():
        task = asyncio.ensure_future(w.wait_for_messages(mailbox, 0, 1, 60))
        for _ in range(5):
            await asyncio.sleep(0)
        w._wake(w._state(mailbox))
        asyncio.get_running_loop().call_soon(task.cancel)
        state["outcome"] = await _outcome(task)

    asyncio.run(scenario())


@then("the wait should end as cancelled within a few seconds")
@then("the save should end as cancelled within a few seconds")
def ended_cancelled(state):
    assert state["outcome"] == "avbruten"


@given("an IMAP client where Bridge never answers searches")
def client(state):
    imap = IMAPClient(_settings())
    mock = AsyncMock()
    mock.select.return_value = OK
    mock.protocol = MagicMock()
    mock.protocol.state = "SELECTED"
    mock.search.side_effect = _hang
    imap._client = mock
    imap.uid_timeout = imap.timeout = 4 * LIMIT
    state["imap"] = imap


@when("the client cancels at the same moment as Bridge answers the APPEND of a draft")
def cancel_at_append(state):
    imap = state["imap"]

    async def scenario():
        holder = {}

        async def append(*_args, **_kwargs):
            asyncio.get_running_loop().call_soon(holder["task"].cancel)
            return OK

        imap._client.append.side_effect = append
        holder["task"] = task = asyncio.ensure_future(imap_drafts._store_draft(imap, b"x", "<m@x>"))
        state["outcome"] = await _outcome(task)

    asyncio.run(scenario())
