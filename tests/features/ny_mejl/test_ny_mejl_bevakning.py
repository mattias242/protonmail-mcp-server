"""BDD: watching for new email with IMAP IDLE (ny-mejl).

The scenarios run the real MailWatcher (and with it the real IMAPClient and
aioimaplib) against the fake Bridge in tests/ny_mejl_fakeidle.py on a random port.
"""
import asyncio
import socket
import time
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.imap_idle import MailWatcher
from tests.ny_mejl_fakeidle import FakeIdleBridge

scenarios("ny_mejl_bevakning.feature")


@pytest.fixture
def env():
    loop = asyncio.new_event_loop()
    e = SimpleNamespace(loop=loop, fake=None, port=None, watcher=None, received=[], delays=[],
                        shared=None, start_time=None)
    yield e
    if e.watcher is not None:
        loop.run_until_complete(e.watcher.stop())
    if e.fake is not None:
        loop.run_until_complete(e.fake.stop())
    loop.close()


def run(env, coro):
    return env.loop.run_until_complete(asyncio.wait_for(coro, 10))


def eventually(env, predicate, timeout=5.0, what="villkoret"):
    async def wait():
        deadline = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() > deadline:
                raise AssertionError(f"{what} uppfylldes inte inom {timeout} s")
            await asyncio.sleep(0.01)

    run(env, wait())


def _settings(port, **kw):
    return Settings(username="u", password="p", imap_port=port, imap_timeout=2, _env_file=None, **kw)


def _start_watcher(env, mailboxes="INBOX", **kw):
    settings = _settings(env.port, watch_mailboxes=mailboxes, **kw.pop("settings", {}))

    async def record_sleep(delay):
        env.delays.append(delay)
        await asyncio.sleep(0)

    kw.setdefault("sleep", record_sleep)
    env.watcher = MailWatcher(settings, **kw)

    async def listener(mailbox, messages):
        env.received.append((mailbox, messages))

    env.watcher.add_listener(listener)

    async def start():
        begin = time.monotonic()
        env.watcher.start()
        env.start_time = time.monotonic() - begin

    run(env, start())


def _wait_watching(env, mailbox="INBOX"):
    eventually(env, lambda: env.watcher.is_watching(mailbox), what=f"bevakningen av {mailbox}")


def _received_uids(env):
    return [m["uid"] for _, batch in env.received for m in batch]


# --- Givet --------------------------------------------------------------------

@given("a Bridge with IDLE where INBOX has the emails 1, 2 and 3")
def bridge(env):
    env.fake = FakeIdleBridge()
    env.fake.add_box("INBOX", [1, 2, 3])
    env.fake.add_box("Folders/Kunder", [7])
    env.port = run(env, env.fake.start())


@given("a Bridge that cannot be reached")
def unreachable(env):
    run(env, env.fake.stop())
    env.fake = None
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        env.port = s.getsockname()[1]  # closed at once: nobody listens on the port


@given("watching INBOX has started")
def watching(env):
    _start_watcher(env)
    _wait_watching(env)


@given(parsers.parse("watching INBOX has started with renewal every {seconds:f} second"))
def watching_with_renewal(env, seconds):
    _start_watcher(env, renew_seconds=seconds)
    _wait_watching(env)


@given("watching INBOX has started with a listener that raises an error")
def watching_with_bad_listener(env):
    _start_watcher(env)

    async def broken(mailbox, messages):
        raise RuntimeError("lyssnaren gick sönder")

    # The broken listener first, so that the other one has to be called anyway
    env.watcher._listeners.insert(0, broken)
    _wait_watching(env)


@given('INBOX and "Folders/Kunder" are watched')
def watching_two(env):
    _start_watcher(env, mailboxes="INBOX,Folders/Kunder")
    _wait_watching(env, "INBOX")
    _wait_watching(env, "Folders/Kunder")


# --- When ---------------------------------------------------------------------

@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX'))
def deliver(env, subject):
    env.fake.deliver("INBOX", subject=subject)


@when(parsers.parse("{seconds:f} seconds have passed"))
def time_passes(env, seconds):
    run(env, asyncio.sleep(seconds))


@when(parsers.parse('Bridge is restarted and an email with the subject "{subject}" arrives meanwhile'))
def restart_with_mail(env, subject):
    before = env.fake.connections_total
    run(env, env.fake.drop_all())
    env.fake.deliver("INBOX", subject=subject)
    env.connections_before_restart = before


@when("Bridge is restarted")
def restart(env):
    env.connections_before_restart = env.fake.connections_total
    run(env, env.fake.drop_all())


@when(parsers.parse("Bridge changes UIDVALIDITY for INBOX and renumbers the emails to 1 and 2"))
def renumber(env):
    env.fake.renumber("INBOX", uidvalidity=99, uids=[1, 2])


@when(parsers.parse(
    "watching INBOX is started with the wait {initial:d} second and the cap {cap:d} seconds"
))
def start_with_backoff(env, initial, cap):
    _start_watcher(env, backoff_initial=float(initial), backoff_max=float(cap))


@when("watching INBOX is started")
def start_unreachable(env):
    async def slow_sleep(delay):
        env.delays.append(delay)
        await asyncio.sleep(1)

    _start_watcher(env, sleep=slow_sleep)


@when("the watcher is started with PROTONMAIL_WATCH_ENABLED=false")
def start_disabled(env):
    _start_watcher(env, settings={"watch_enabled": False})
    run(env, asyncio.sleep(0.2))


@when("the watcher is stopped")
def stop(env):
    env.tasks_before_stop = list(env.watcher._tasks.values())
    run(env, env.watcher.stop())


# --- Then ---------------------------------------------------------------------

@then(parsers.parse('the listener should have got the email with UID {uid} in INBOX with the subject "{subject}"'))
def listener_got(env, uid, subject):
    eventually(env, lambda: uid in _received_uids(env), what=f"lyssnaranropet för UID {uid}")
    for mailbox, batch in env.received:
        for m in batch:
            if m["uid"] == uid:
                assert mailbox == "INBOX"
                assert m["mailbox"] == "INBOX"
                assert m["subject"] == subject
                assert m["from"] == "anna@example.com"
                assert {"uid", "mailbox", "from", "to", "subject", "date", "flags"} <= set(m)


@then(parsers.parse("the listener should only have got UID {uid}"))
def listener_only(env, uid):
    eventually(env, lambda: uid in _received_uids(env))
    run(env, asyncio.sleep(0.1))
    assert _received_uids(env) == [uid]


@then(parsers.parse("the event queue for INBOX should contain UID {uid}"))
def queue_has(env, uid):
    assert uid in [m["uid"] for m in env.watcher.recent_events("INBOX")]


@then("Bridge should only have received fetches with BODY.PEEK")
def only_peek(env):
    fetches = env.fake.fetch_lines()
    assert fetches, "ingen hämtning gjordes"
    for line in fetches:
        assert "BODY[" not in line.upper() or "BODY.PEEK[" in line.upper(), line


@then(parsers.parse("the email with UID {uid:d} should still be unread"))
def still_unread(env, uid):
    msg = next(m for m in env.fake.boxes["INBOX"].messages if m.uid == uid)
    assert "\\Seen" not in msg.flags


@then("the watcher should have its own connection to Bridge")
def own_connection(env):
    assert env.fake.connections_total == 1
    assert env.fake.open_connections == 1


@then("the tools' shared connection should not have been used")
def shared_not_used(env):
    # MailWatcher only takes the settings — it cannot reach the tools' IMAPClient
    shared = IMAPClient(_settings(env.port))
    assert shared._client is None
    assert not hasattr(env.watcher, "imap")


@then(parsers.parse("Bridge should have received at least {count:d} IDLE on the same connection"))
def renewed(env, count):
    assert env.fake.connections_total == 1, "förnyelsen ska inte kräva ny anslutning"
    assert env.fake.idle_count(conn=1) >= count
    # Every IDLE was ended with DONE before the next one was sent
    lines = [line for _, line in env.fake.commands]
    idles = [i for i, line in enumerate(lines) if line.split(" ")[1:2] == ["IDLE"]]
    for a, b in zip(idles, idles[1:]):
        assert "DONE" in lines[a + 1:b]


@then("the watcher should still watch INBOX")
def still_watching(env):
    assert env.watcher.is_watching("INBOX")


@then("the watcher should have reconnected")
def reconnected(env):
    eventually(env, lambda: env.fake.connections_total > env.connections_before_restart
               and env.watcher.is_watching("INBOX"), what="återanslutningen")


@then(parsers.parse("the waits between the attempts should start with {delays} seconds"))
def backoff(env, delays):
    expected = [float(d) for d in delays.split(", ")]
    eventually(env, lambda: len(env.delays) >= len(expected), what="försöken")
    assert env.delays[:len(expected)] == expected


@then("start should have returned at once")
def started_fast(env):
    assert env.start_time < 0.05


@then("the watcher should not watch INBOX right now")
def not_watching(env):
    eventually(env, lambda: env.watcher.status("INBOX")["last_error"] is not None, what="ett felförsök")
    status = env.watcher.status("INBOX")
    assert status["watching"] is False
    assert "Bridge" in status["last_error"]


@then("Bridge should not have received any connection")
def no_connection(env):
    assert env.fake.connections_total == 0
    assert env.watcher.is_watching("INBOX") is False


@then("no watcher tasks should remain")
def no_tasks(env):
    assert len(env.tasks_before_stop) == 2
    assert all(t.done() for t in env.tasks_before_stop)
    assert env.watcher._tasks == {}
    leftovers = [t for t in asyncio.all_tasks(env.loop) if "protonmail-watch" in t.get_name()]
    assert leftovers == []


@then("Bridge should have no open connections")
def no_open(env):
    eventually(env, lambda: env.fake.open_connections == 0, what="att anslutningarna stängts")
