"""BDD: a disconnection in the middle of a call gives ConnectionError at once (K4)."""
import asyncio
import time
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from tests.efterfix_imap_avbrott import DroppingBridge

scenarios("efterfix_imap_avbrott.feature")


@pytest.fixture
def env():
    loop = asyncio.new_event_loop()
    e = SimpleNamespace(loop=loop, fake=None, client=None, results=[], errors=[], elapsed=None)
    yield e
    if e.client is not None:
        loop.run_until_complete(e.client.disconnect())
    if e.fake is not None:
        loop.run_until_complete(e.fake.stop())
    loop.close()


def _start(env, command, when_):
    env.fake = DroppingBridge(command, when_)
    env.loop.run_until_complete(env.fake.start())


@given(parsers.parse('a Bridge that closes the connection after the answer to "{command}"'))
def drops_after(env, command):
    _start(env, command, "after")


@given(parsers.parse('a Bridge that closes the connection instead of answering "{command}"'))
def drops_instead(env, command):
    _start(env, command, "instead")


def _client(env, timeout):
    if env.client is None:
        env.client = IMAPClient(Settings(
            username="u", password="p", imap_port=env.fake.port, imap_timeout=timeout, _env_file=None,
        ))
    return env.client


def _attempt(env, coro):
    start = time.monotonic()
    try:
        env.results.append(env.loop.run_until_complete(asyncio.wait_for(coro, 30)))
    except Exception as exc:  # noqa: BLE001 — scenariot kontrollerar felet
        env.errors.append(exc)
    env.elapsed = time.monotonic() - start


@when(parsers.parse("I search for unread messages with the timeout {timeout:d} seconds"))
@when(parsers.parse("I search for unread messages with the timeout {timeout:d} seconds again"))
def search(env, timeout):
    _attempt(env, _client(env, timeout).search_messages("INBOX", unseen=True))


@when(parsers.parse("I mark email {uid} as read with the timeout {timeout:d} seconds"))
def mark_read(env, uid, timeout):
    _attempt(env, _client(env, timeout).set_flags("INBOX", uid, r"(\Seen)", add=True))


@then("I should get an error saying that the connection broke")
def connection_lost_error(env):
    assert len(env.errors) == 1, env.errors
    assert isinstance(env.errors[0], ConnectionError), repr(env.errors[0])
    assert "bröts" in str(env.errors[0])


@then(parsers.parse("the error should come within {seconds:d} second"))
def fast(env, seconds):
    assert env.elapsed < seconds, env.elapsed


@then(parsers.parse("the second search should give {count:d} hits"))
def second_ok(env, count):
    assert len(env.results) == 1, (env.results, env.errors)
    assert env.results[0]["total"] == count
