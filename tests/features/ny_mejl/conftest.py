"""Shared steps for the tool scenarios for new email (ny-mejl).

The tools run with a real shared IMAPClient and a real MailWatcher against
the fake Bridge in tests/ny_mejl_fakeidle.py.
"""
import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pytest_bdd import given, parsers, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.imap_idle import MailWatcher
from protonmail_mcp.server import AppContext
from protonmail_mcp.tools import new_mail
from protonmail_mcp.tools.messages import list_emails
from tests import sdk_support as sdk
from tests.llm_kontrakt_support import client_session, text_of
from tests.ny_mejl_fakeidle import FakeIdleBridge

@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(new_mail, "POLL_INTERVAL", 0.1)
    loop = asyncio.new_event_loop()
    e = SimpleNamespace(loop=loop, fake=None, app=None, ctx=None, result=None, elapsed=None,
                        list_done_at=None, wait_done_at=None, monkeypatch=monkeypatch)
    yield e
    if e.app is not None:
        loop.run_until_complete(e.app.watcher.stop())
        loop.run_until_complete(e.app.imap.disconnect())
    if e.fake is not None:
        loop.run_until_complete(e.fake.stop())
    loop.close()


def run(env, coro):
    return env.loop.run_until_complete(asyncio.wait_for(coro, 15))


def eventually(env, predicate, timeout=5.0):
    async def wait():
        deadline = time.monotonic() + timeout
        while not predicate():
            assert time.monotonic() < deadline, "villkoret uppfylldes inte"
            await asyncio.sleep(0.01)

    run(env, wait())


def _app(env, enabled):
    settings = Settings(username="u", password="p", imap_port=env.fake.port, imap_timeout=2,
                        watch_enabled=enabled, _env_file=None)

    async def make():
        watcher = MailWatcher(settings)
        watcher.start()
        return AppContext(imap=IMAPClient(settings), smtp=None, watcher=watcher)

    env.app = run(env, make())
    env.ctx = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=env.app))


@given("a Bridge with IDLE where INBOX has the emails 1, 2 and 3")
def bridge(env):
    env.fake = FakeIdleBridge()
    env.fake.add_box("INBOX", [1, 2, 3])
    env.fake.add_box("Folders/Kunder", [7])
    run(env, env.fake.start())


@given("the server watches INBOX")
def watching(env):
    _app(env, enabled=True)
    eventually(env, lambda: env.app.watcher.is_watching("INBOX"))


@given("watching is switched off")
def not_watching(env):
    _app(env, enabled=False)


@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX and the watcher has seen it'))
def deliver_seen(env, subject):
    uid = env.fake.deliver("INBOX", subject=subject)
    eventually(env, lambda: str(uid) in [m["uid"] for m in env.app.watcher.recent_events("INBOX")])


@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX'))
def deliver(env, subject):
    env.fake.deliver("INBOX", subject=subject)


@when("I call check_new_emails for INBOX")
def check(env):
    env.result = run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX"))


@when(parsers.parse('I call check_new_emails for INBOX with since_uid "{uid}"'))
def check_since(env, uid):
    env.result = run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX", since_uid=uid))


@when(parsers.parse(
    'I wait for new emails in INBOX for at most {timeout:d} seconds and an email with the subject "{subject}" arrives after {delay:f} seconds'
))
def wait_with_mail(env, timeout, subject, delay):
    async def scenario():
        async def later():
            await asyncio.sleep(delay)
            env.fake.deliver("INBOX", subject=subject)

        task = asyncio.create_task(later())
        begin = time.monotonic()
        env.result = await new_mail.wait_for_new_email(env.ctx, mailbox="INBOX", timeout_seconds=timeout)
        env.elapsed = time.monotonic() - begin
        await task

    run(env, scenario())


@when(parsers.parse("I wait for new emails in INBOX for at most {timeout:d} seconds"))
def wait_plain(env, timeout):
    begin = time.monotonic()
    env.result = run(env, new_mail.wait_for_new_email(env.ctx, mailbox="INBOX", timeout_seconds=timeout))
    env.elapsed = time.monotonic() - begin


@when(parsers.parse("I wait for new emails in INBOX for at most {timeout:d} seconds and list INBOX meanwhile"))
def wait_and_list(env, timeout):
    async def scenario():
        async def waiter():
            env.result = await new_mail.wait_for_new_email(env.ctx, mailbox="INBOX", timeout_seconds=timeout)
            env.wait_done_at = time.monotonic()

        task = asyncio.create_task(waiter())
        await asyncio.sleep(0.3)
        listing = await asyncio.wait_for(list_emails(env.ctx, mailbox="INBOX"), 2)
        env.list_done_at = time.monotonic()
        assert [m["uid"] for m in listing["messages"]] == ["3", "2", "1"]
        await task

    run(env, scenario())


@when(parsers.parse("I call wait_for_new_email with timeout_seconds {timeout:d}"))
def call_out_of_range(env, timeout):
    env.imap_mock = AsyncMock()
    from protonmail_mcp import config

    settings = Settings(username="u", password="p", _env_file=None)
    env.monkeypatch.setattr(config, "get_settings", lambda: settings)

    async def call():
        async with client_session(env.monkeypatch, imap=env.imap_mock) as session:
            return await session.call_tool("wait_for_new_email", {"timeout_seconds": timeout})

    env.result = run(env, call())


def _uids(env):
    return [m["uid"] for m in env.result["messages"]]


@then(parsers.parse('the response should contain the UIDs "{uids}" with mailbox "{mailbox}"'))
def has_uids(env, uids, mailbox):
    assert _uids(env) == uids.split(","), env.result
    assert all(m["mailbox"] == mailbox for m in env.result["messages"])
    assert env.result["mailbox"] == mailbox
    for m in env.result["messages"]:
        assert {"uid", "mailbox", "from", "to", "subject", "date", "message_id", "flags"} <= set(m)


@then("the response should contain no emails")
def no_messages(env):
    assert env.result["messages"] == [], env.result


@then("the response should say that INBOX is watched")
def says_watching(env):
    assert env.result["watching"] is True
    assert env.result["source"] == "watcher"


@then("the response should say that INBOX is not watched")
def says_not_watching(env):
    assert env.result["watching"] is False
    assert env.result["source"] == "imap"


@then("the response should have the time of the latest event")
def has_last_event(env):
    assert env.result["last_event"] and "T" in env.result["last_event"]


@then(parsers.parse('the note should mention "{text}"'))
def note_mentions(env, text):
    assert text in (env.result["note"] or ""), env.result


@then("Bridge should only have received fetches with BODY.PEEK")
def only_peek(env):
    fetches = env.fake.fetch_lines()
    assert fetches
    for line in fetches:
        assert "BODY[" not in line.upper() or "BODY.PEEK[" in line.upper(), line


@then("no email in INBOX should be marked as read")
def none_read(env):
    assert all("\\Seen" not in m.flags for m in env.fake.boxes["INBOX"].messages)


@then("the wait should not have timed out")
def not_timed_out(env):
    assert env.result["timed_out"] is False


@then("the wait should have timed out")
def timed_out(env):
    assert env.result["timed_out"] is True


@then(parsers.parse("the wait should have taken under {seconds:d} seconds"))
def quick(env, seconds):
    assert env.elapsed < seconds


@then("the listing should have finished while the wait was going on")
def listed_during_wait(env):
    assert env.list_done_at < env.wait_done_at - 1
    assert env.result["timed_out"] is True


@then("the call should be rejected without Bridge being contacted")
def rejected(env):
    assert sdk.wire(env.result).get("isError")
    assert "timeout_seconds" in text_of(env.result)
    # client_session does bool(imap); no other calls may have happened
    assert [c for c in env.imap_mock.mock_calls if c[0] != "__bool__"] == []
