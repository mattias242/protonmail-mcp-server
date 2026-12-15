"""BDD: a cancellation that coincides with Bridge's response is not lost (bpo-42130 on Python 3.10/3.11)."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_bdd import given, scenarios, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient

scenarios("efterfix_l7_avbrott.feature")

OK = SimpleNamespace(result="OK", lines=[])
LIMIT = 5.0


async def _hang(*_args, **_kwargs):
    await asyncio.Event().wait()


@pytest.fixture
def state():
    return {}


@given("an IMAP client where Bridge never answers UID commands")
def client(state):
    imap = IMAPClient(Settings(username="u@example.com", password="pw", _env_file=None))
    mock = AsyncMock()
    mock.select.return_value = OK
    mock.protocol = MagicMock()
    mock.protocol.state = "SELECTED"
    mock.uid.side_effect = _hang
    imap._client = mock
    state["mock"] = mock  # anslutningen kastas efter avbrottet
    imap.uid_timeout = imap.timeout = 4 * LIMIT
    state["imap"] = imap


@given("the client cancels the call at the same moment as Bridge answers NOOP")
def cancel_at_noop(state):
    async def answer(*_args, **_kwargs):
        asyncio.get_running_loop().call_soon(state["task"].cancel)
        return OK
    state["imap"]._client.noop.side_effect = answer


@when('I mark the email with UID "1" in "INBOX" as read')
def mark_read(state):
    imap = state["imap"]

    async def scenario():
        state["task"] = task = asyncio.ensure_future(imap.set_flags("INBOX", "1", r"(\Seen)", True))
        done, _ = await asyncio.wait({task}, timeout=LIMIT)
        state["outcome"] = "avbruten" if done and task.cancelled() else "hängde kvar eller kördes vidare"
        if not done:
            task.cancel()
            await asyncio.wait({task})
        acquired = asyncio.ensure_future(imap._lock.acquire())
        got, _ = await asyncio.wait({acquired}, timeout=LIMIT)
        state["lock_free"] = bool(got)
        if got:
            imap._lock.release()

    asyncio.run(scenario())


@then("the call should end as cancelled within a few seconds")
def ended_cancelled(state):
    assert state["outcome"] == "avbruten"


@then("the next call should be able to take the lock at once")
def lock_free(state):
    assert state["lock_free"]


@then("the flag change should never have been sent to Bridge")
def no_store(state):
    assert all(c.args[0] != "store" for c in state["mock"].uid.call_args_list)
