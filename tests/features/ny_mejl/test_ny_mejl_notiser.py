"""BDD: the watcher's new emails become resource notifications to subscribers (ny-mejl).

The real server with its real lifespan (watching against the fake Bridge in
tests/ny_mejl_fakeidle.py) and an MCP client session in memory.
"""
import asyncio
import time

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import config
from protonmail_mcp.config import Settings
from protonmail_mcp.server import mcp, register_tools
from tests import sdk_support as sdk
from tests.ny_mejl_fakeidle import FakeIdleBridge

scenarios("ny_mejl_notiser.feature")


@pytest.fixture
def state(monkeypatch, tmp_path):
    return {"monkeypatch": monkeypatch, "tmp": tmp_path, "mailboxes": "INBOX", "subscribe": None,
            "deliver_to": None, "notes": []}


@given("a Bridge with IDLE where INBOX has the emails 1, 2 and 3")
def bridge(state):
    state["boxes"] = {"INBOX": [1, 2, 3], "Folders/Kunder": [7]}


@given(parsers.parse('a client that is connected to the server and subscribes to "{uri}"'))
def subscribed(state, uri):
    state["subscribe"] = uri


@given(parsers.parse('the server also watches "{mailbox}"'))
def also_watch(state, mailbox):
    state["mailboxes"] += f",{mailbox}"


@when("an email arrives in INBOX")
def mail_to_inbox(state):
    _run(state, "INBOX")


@when(parsers.parse('an email arrives in "{mailbox}"'))
def mail_to(state, mailbox):
    _run(state, mailbox)


def _run(state, mailbox):
    register_tools()
    settings = Settings(username="u", password="p", imap_timeout=2, attachment_dir=state["tmp"] / "b",
                        watch_mailboxes=state["mailboxes"], _env_file=None)

    async def handler(message):
        uri = sdk.resource_updated_uri(message)
        if uri is not None:
            state["notes"].append(uri)

    async def scenario():
        fake = FakeIdleBridge()
        for name, uids in state["boxes"].items():
            fake.add_box(name, uids)
        port = await fake.start()
        state["monkeypatch"].setattr(config, "get_settings",
                                     lambda: settings.model_copy(update={"imap_port": port}))
        try:
            async with sdk.connect(mcp, message_handler=handler) as session:
                await session.subscribe_resource(state["subscribe"])
                # Wait until every watched mailbox is in IDLE
                watched = len(state["mailboxes"].split(","))
                deadline = time.monotonic() + 5
                while len({n for n, line in fake.commands if " IDLE" in line}) < watched:
                    assert time.monotonic() < deadline, "bevakningen kom aldrig i IDLE"
                    await asyncio.sleep(0.01)
                fake.deliver(mailbox, subject="Nytt")
                deadline = time.monotonic() + 1.5
                while not state["notes"] and time.monotonic() < deadline:
                    await asyncio.sleep(0.01)
        finally:
            await fake.stop()

    asyncio.run(scenario())


@then(parsers.parse('the client should get the notification resources/updated for "{uri}"'))
def got_note(state, uri):
    assert state["notes"] == [uri]


@then("the client should not get any notification")
def no_note(state):
    assert state["notes"] == []
