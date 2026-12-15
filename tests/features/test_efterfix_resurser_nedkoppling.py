"""BDD: a real session is forgotten when it closes, before any notification (efterfix-resurser, R4-4).

Protects the dependency on mcp's private BaseSession._exit_stack: if the hook does not
attach to a real ServerSession the scenario fails, since the registry then
still has the session (otherwise it is only cleaned up when a notification
to it fails).
"""
import asyncio

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import subscriptions
from tests.efterfix_resurser_support import Collector, client_session

scenarios("efterfix_resurser_nedkoppling.feature")


@pytest.fixture(autouse=True)
def _empty_registry():
    subscriptions.registry.clear()
    yield
    subscriptions.registry.clear()


@pytest.fixture
def state(monkeypatch):
    sent = []
    original = subscriptions._send

    async def counting_send(session, uri):
        sent.append(uri)
        await original(session, uri)

    monkeypatch.setattr(subscriptions, "_send", counting_send)
    return {"uris": [], "sent": sent}


@given(parsers.parse('a real client session subscribes to "{first}" and "{second}"'))
def subscribes(state, first, second):
    state["uris"] = [first, second]


@when("the client disconnects")
def disconnects(monkeypatch, state):
    async def run():
        async with client_session(monkeypatch, message_handler=Collector()) as session:
            for uri in state["uris"]:
                await session.subscribe_resource(uri)
            state["during"] = subscriptions.registry.sessions()
        # No notification, no ping: only that the session has closed
        state["after"] = subscriptions.registry.sessions()
        state["hooked_after"] = set(subscriptions.registry._hooked)

    asyncio.run(run())


@then("no session should remain in the subscription registry")
def registry_empty(state):
    assert len(state["during"]) == 1, "prenumerationen registrerades inte"
    assert state["after"] == [], "sessionen glömdes inte när den stängdes (fäster kroken på _exit_stack?)"
    assert state["hooked_after"] == set()


@then("no notification should have been sent")
def nothing_sent(state):
    assert state["sent"] == []
