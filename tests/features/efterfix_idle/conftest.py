"""Shared steps for the efterfix-idle scenarios (watching for new email).

The scenarios run the real MailWatcher, the real tools and the real
IMAPClient (with aioimaplib) against the fake Bridge in tests/ny_mejl_fakeidle.py,
which queues EXISTS and answers NO to a UID search in an empty mailbox as Bridge does.
"""
import asyncio
import time
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.imap_idle import MailWatcher
from protonmail_mcp.server import AppContext
from protonmail_mcp.tools import new_mail
from tests.ny_mejl_fakeidle import FakeIdleBridge


@pytest.fixture
def env(monkeypatch):
    loop = asyncio.new_event_loop()
    e = SimpleNamespace(loop=loop, fake=None, port=None, watcher=None, app=None, ctx=None,
                        received=[], delays=[], result=None, error=None, elapsed=None,
                        monkeypatch=monkeypatch, cleanups=[])
    yield e
    for cleanup in e.cleanups:
        loop.run_until_complete(cleanup())
    if e.app is not None:
        loop.run_until_complete(e.app.imap.disconnect())
    if e.watcher is not None:
        loop.run_until_complete(e.watcher.stop())
    if e.fake is not None:
        loop.run_until_complete(e.fake.stop())
    loop.close()


def run(env, coro, timeout=15):
    return env.loop.run_until_complete(asyncio.wait_for(coro, timeout))


def eventually(env, predicate, timeout=5.0, what="villkoret"):
    async def wait():
        deadline = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() > deadline:
                raise AssertionError(f"{what} uppfylldes inte inom {timeout} s")
            await asyncio.sleep(0.01)

    run(env, wait(), timeout + 5)


def settings(env, **kw):
    kw.setdefault("imap_timeout", 2)
    return Settings(username="u", password="p", imap_port=env.port, _env_file=None, **kw)


def start_watcher(env, mailboxes="INBOX", settings_kw=None, **kw):
    s = settings(env, watch_mailboxes=mailboxes, **(settings_kw or {}))

    async def record_sleep(delay):
        env.delays.append(delay)
        await asyncio.sleep(0)

    kw.setdefault("sleep", record_sleep)
    env.watcher = MailWatcher(s, **kw)

    async def listener(mailbox, messages):
        env.received.append((mailbox, messages))

    env.watcher.add_listener(listener)
    env.app = AppContext(imap=IMAPClient(s), smtp=None, watcher=env.watcher)
    env.ctx = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=env.app))

    async def start():
        env.watcher.start()

    run(env, start())


def wait_watching(env, mailbox="INBOX"):
    eventually(env, lambda: env.watcher.is_watching(mailbox), what=f"bevakningen av {mailbox}")


def queue_uids(env, mailbox="INBOX"):
    return sorted(int(m["uid"]) for m in env.watcher.recent_events(mailbox))


@given("a Bridge with IDLE where INBOX has the emails 1, 2 and 3")
def bridge(env):
    env.fake = FakeIdleBridge()
    env.fake.add_box("INBOX", [1, 2, 3])
    env.port = run(env, env.fake.start())


@given(parsers.parse("watching INBOX has started with renewal every {seconds:f} seconds"))
def watching_with_renewal(env, seconds):
    start_watcher(env, renew_seconds=seconds)
    wait_watching(env)


@then(parsers.parse('the event queue for INBOX should contain the UIDs "{uids}" within {seconds:f} seconds'))
def queue_has_within(env, seconds, uids):
    wanted = [int(u) for u in uids.split(",")]
    eventually(env, lambda: queue_uids(env) == wanted, timeout=seconds, what=f"händelsekön {wanted}")


@given("check_new_emails has been called for INBOX")
def checked_once(env):
    run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX"))


@when("I call check_new_emails for INBOX")
def check(env):
    env.error = None
    try:
        env.result = run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX"))
    except Exception as exc:  # noqa: BLE001 — scenariot kontrollerar felet
        env.error = exc


@when(parsers.parse("{seconds:f} seconds have passed"))
def time_passes(env, seconds):
    run(env, asyncio.sleep(seconds))


@then(parsers.parse('the response should contain the UIDs "{uids}"'))
def has_uids(env, uids):
    assert env.error is None, env.error
    assert [m["uid"] for m in env.result["messages"]] == uids.split(","), env.result


@then("the response should contain no emails")
def no_messages(env):
    assert env.error is None, env.error
    assert env.result["messages"] == [], env.result


@then(parsers.parse('the note should mention "{text}"'))
def note_mentions(env, text):
    assert text in (env.result["note"] or ""), env.result
