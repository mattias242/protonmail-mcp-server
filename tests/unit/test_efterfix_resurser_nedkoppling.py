"""The hook on the SDK's real connection (efterfix-resurser, R4-4).

subscriptions.SubscriptionRegistry forgets a session when the connection closes,
via the connection's exit stack (Connection.exit_stack), which it reaches through
ServerSession._connection, a private API in mcp. The tests here use a real
ServerSession in memory, so that they fail if mcp renames the attributes or
stops closing the exit stack.
"""
import asyncio
from contextlib import AsyncExitStack

import pytest

from protonmail_mcp import subscriptions
from tests.efterfix_resurser_support import client_session


@pytest.fixture(autouse=True)
def _empty_registry():
    subscriptions.registry.clear()
    yield
    subscriptions.registry.clear()


def _subscribe_then_disconnect(monkeypatch, subscriptions_count=1):
    seen = {}

    async def run():
        async with client_session(monkeypatch) as session:
            for _ in range(subscriptions_count):
                await session.subscribe_resource("mailbox://INBOX")
            seen["sessions"] = subscriptions.registry.sessions()
            (server_session,) = seen["sessions"]
            seen["session"] = server_session
            seen["hooked"] = id(server_session) in subscriptions.registry._hooked
        seen["after"] = subscriptions.registry.sessions()

    asyncio.run(run())
    return seen


def test_real_session_has_a_connection_with_an_exit_stack(monkeypatch):
    seen = _subscribe_then_disconnect(monkeypatch)
    from mcp.server.session import ServerSession

    assert isinstance(seen["session"], ServerSession)
    connection = getattr(seen["session"], "_connection", None)
    assert isinstance(getattr(connection, "exit_stack", None), AsyncExitStack)


def test_requests_on_one_connection_are_one_session(monkeypatch):
    """The SDK gives every message a new session object; the registry must still see one session."""
    assert len(_subscribe_then_disconnect(monkeypatch, subscriptions_count=3)["sessions"]) == 1


def test_hook_is_attached_to_a_real_session(monkeypatch):
    assert _subscribe_then_disconnect(monkeypatch)["hooked"] is True


def test_real_session_is_forgotten_on_disconnect_without_any_notification(monkeypatch):
    sent = []

    async def no_send(session, uri):  # a notification would also clean up — it must not be needed
        sent.append(uri)

    monkeypatch.setattr(subscriptions, "_send", no_send)
    assert _subscribe_then_disconnect(monkeypatch)["after"] == []
    assert sent == []


def test_fails_when_the_hook_does_not_attach(monkeypatch):
    """A check of the test: without the hook the session stays (so the test above protects something)."""
    monkeypatch.setattr(subscriptions.SubscriptionRegistry, "_forget_on_exit", lambda self, s: None)
    assert len(_subscribe_then_disconnect(monkeypatch)["after"]) == 1
