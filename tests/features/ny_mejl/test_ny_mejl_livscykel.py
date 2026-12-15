"""BDD: the watcher is started and stopped in the server's lifespan (ny-mejl)."""
import asyncio
import socket
import time
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from pytest_bdd import given, scenarios, then, when

from protonmail_mcp import config
from protonmail_mcp.config import Settings
from protonmail_mcp.server import lifespan, mcp
from tests.ny_mejl_fakeidle import FakeIdleBridge

scenarios("ny_mejl_livscykel.feature")


@pytest.fixture
def env(tmp_path):
    loop = asyncio.new_event_loop()
    e = SimpleNamespace(loop=loop, fake=None, port=None, overrides={}, cm=None, app=None,
                        elapsed=None, tmp=tmp_path)
    yield e
    if e.cm is not None:
        loop.run_until_complete(e.cm.__aexit__(None, None, None))
    if e.fake is not None:
        loop.run_until_complete(e.fake.stop())
    loop.close()


def run(env, coro):
    return env.loop.run_until_complete(asyncio.wait_for(coro, 10))


def eventually(env, predicate, timeout=5.0):
    async def wait():
        deadline = time.monotonic() + timeout
        while not predicate():
            assert time.monotonic() < deadline, "villkoret uppfylldes inte"
            await asyncio.sleep(0.01)

    run(env, wait())


@given("Bridge cannot be reached")
def unreachable(env):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        env.port = s.getsockname()[1]


@given("a Bridge with IDLE where INBOX has the emails 1, 2 and 3")
def bridge(env):
    env.fake = FakeIdleBridge()
    env.fake.add_box("INBOX", [1, 2, 3])
    env.port = run(env, env.fake.start())


@given("PROTONMAIL_WATCH_ENABLED is false")
def disabled(env):
    env.overrides["watch_enabled"] = False


@when("the server starts")
def server_starts(env):
    settings = Settings(username="u", password="p", imap_port=env.port, imap_timeout=2,
                        attachment_dir=env.tmp / "bilagor", _env_file=None, **env.overrides)

    async def enter():
        with patch.object(config, "get_settings", return_value=settings):
            env.cm = lifespan(mcp)
            begin = time.monotonic()
            env.app = await env.cm.__aenter__()
            env.elapsed = time.monotonic() - begin

    run(env, enter())


@when("the server is closed")
def server_stops(env):
    env.tasks = list(env.app.watcher._tasks.values())
    cm, env.cm = env.cm, None
    run(env, cm.__aexit__(None, None, None))


@then("the start-up should have taken under half a second")
def fast(env):
    assert env.elapsed < 0.5


@then("the session should have a watcher of INBOX that is not connected")
def watcher_not_connected(env):
    assert env.app.watcher.mailboxes == ["INBOX"]
    assert env.app.watcher.is_watching("INBOX") is False


@then("the watcher of INBOX should connect")
def connects(env):
    eventually(env, lambda: env.app.watcher.is_watching("INBOX"))


@then("no watcher tasks should remain")
def no_tasks(env):
    assert env.tasks and all(t.done() for t in env.tasks)
    assert not [t for t in asyncio.all_tasks(env.loop) if "protonmail-watch" in t.get_name()]


@then("Bridge should have no open connections")
def closed(env):
    eventually(env, lambda: env.fake.open_connections == 0)


@then("the session should have a watcher that is switched off")
def watcher_disabled(env):
    assert env.app.watcher.enabled is False
    assert env.app.watcher._tasks == {}


@then("Bridge should not have received any connection")
def no_connection(env):
    run(env, asyncio.sleep(0.1))
    assert env.fake.connections_total == 0
