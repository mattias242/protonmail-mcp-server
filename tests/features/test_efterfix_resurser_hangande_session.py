"""BDD: a hanging session is forgotten after N time limits in a row (efterfix-resurser, R4-3)."""
import asyncio
import logging

import anyio
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import resources, subscriptions
from tests.efterfix_resurser_support import Collector, client_session

scenarios("efterfix_resurser_hangande_session.feature")

TIMEOUT = 0.2


@pytest.fixture(autouse=True)
def _setup(monkeypatch):
    subscriptions.registry.clear()
    monkeypatch.setattr(subscriptions, "SEND_TIMEOUT_SECONDS", TIMEOUT)
    yield
    subscriptions.registry.clear()


@pytest.fixture
def state():
    return {}


class _Scripted:
    """A session whose notifications take too long according to a schedule (True = too slow)."""

    def __init__(self, script):
        self.script = list(script)
        self.sent = []

    async def send_resource_updated(self, uri):
        if self.script.pop(0):
            await anyio.sleep(TIMEOUT * 5)
        self.sent.append(str(uri))


@given(parsers.parse('a session that has stopped reading and a session that reads subscribe to the mailbox resource for "{mailbox}"'))
def slow_and_fast(state, mailbox):
    state["mailbox"] = mailbox


@when(parsers.parse('the server reports that the mailbox resource for "{mailbox}" has changed until the hanging session has hit three time limits in a row'))
def notify_until_forgotten(monkeypatch, state, caplog, mailbox):
    uri = resources.mailbox_uri(mailbox)
    fast = Collector()
    stop_reading = anyio.Event()

    async def run():
        async with client_session(monkeypatch, stop_reading=stop_reading) as slow_client, \
                client_session(monkeypatch, message_handler=fast) as fast_client:
            await slow_client.subscribe_resource(uri)
            (slow_session,) = subscriptions.registry.sessions()
            await fast_client.subscribe_resource(uri)
            stop_reading.set()  # the first client stops reading
            sent = 0
            # The memory stream buffers a few notifications before the sending starts to wait
            with caplog.at_level(logging.INFO, logger="protonmail_mcp.subscriptions"):
                while slow_session in subscriptions.registry.sessions() and sent < 20:
                    await subscriptions.notify_resource_updated(uri)
                    sent += 1
            await fast_client.send_ping()
            state["sent"] = sent
            state["slow"] = slow_session
            state["left"] = subscriptions.registry.sessions()
            state["fast_received"] = list(fast.uris)

    asyncio.run(run())
    state["log"] = caplog.text


@given(parsers.parse('a session subscribes to the mailbox resource for "{mailbox}"'))
def one_session(state, mailbox):
    state["mailbox"] = mailbox


@given("the notification to it takes too long twice, then succeeds, and then takes too long twice more")
def scripted(state):
    state["session"] = _Scripted([True, True, False, True, True])
    subscriptions.registry.subscribe(state["session"], resources.mailbox_uri(state["mailbox"]))


@when(parsers.parse('the server reports that the mailbox resource for "{mailbox}" has changed five times'))
def notify_five(mailbox):
    async def run():
        for _ in range(5):
            await subscriptions.notify_resource_updated(resources.mailbox_uri(mailbox))

    asyncio.run(run())


@then("the hanging session's subscriptions should be removed")
def slow_forgotten(state):
    assert state["slow"] not in state["left"], f"glömdes inte efter {state['sent']} notiser"
    assert len(state["left"]) == 1


@then("it should be logged that the session was forgotten")
def logged(state):
    assert "gånger i rad" in state["log"] and "tas bort" in state["log"], state["log"]


@then("the session that reads should still subscribe and have got every notification")
def fast_ok(state):
    assert state["fast_received"] == [resources.mailbox_uri(state["mailbox"])] * state["sent"]


@then(parsers.parse('the session should still subscribe to the mailbox resource for "{mailbox}"'))
def still_subscribed(state, mailbox):
    assert subscriptions.registry.subscribers(resources.mailbox_uri(mailbox)) == [
        (state["session"], resources.mailbox_uri(mailbox))
    ]
