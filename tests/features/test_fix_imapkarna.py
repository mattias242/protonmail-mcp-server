"""BDD tests for the IMAP connection's life cycle, against a fake Bridge."""
import asyncio
import time
from types import SimpleNamespace

import pytest
from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from tests.fix_imapkarna_fakeimap import FakeBridge

scenarios("fix_imapkarna.feature")


@pytest.fixture
def env():
    loop = asyncio.new_event_loop()
    bridge = FakeBridge()
    loop.run_until_complete(bridge.start())
    settings = Settings(username="u@example.com", password="pw", imap_port=bridge.port, _env_file=None)
    e = SimpleNamespace(loop=loop, bridge=bridge, client=IMAPClient(settings), result=None, error=None)
    # Short timeouts so that the scenarios about missing responses run quickly
    e.client.timeout = 0.3
    e.client.uid_timeout = 0.3
    e.client.noop_timeout = 0.3
    e.run = loop.run_until_complete
    yield e
    loop.run_until_complete(e.client.disconnect())
    loop.run_until_complete(bridge.stop())
    loop.close()


async def _guarded(coro, limit=5.0):
    """Run coro but cancel after limit seconds, so that a hanging call becomes a test failure."""
    task = asyncio.ensure_future(coro)
    done, _ = await asyncio.wait({task}, timeout=limit)
    if not done:
        task.cancel()
        raise RuntimeError(f"Anropet hängde i mer än {limit:g} s")
    return task.result()


def _attempt(env, coro):
    started = time.monotonic()
    try:
        env.result = env.run(_guarded(coro))
        env.error = None
    except Exception as exc:  # noqa: BLE001 — scenariot kontrollerar felet
        env.result = None
        env.error = exc
    finally:
        env.elapsed = time.monotonic() - started


@given(parsers.parse('a Bridge with the mailbox "{mailbox}" that contains {count:d} messages'))
def bridge_with_mailbox(env, mailbox, count):
    env.bridge.add_mailbox(mailbox, [f"Meddelande {i}" for i in range(1, count + 1)])


@given(parsers.parse('I have just listed the emails in "{mailbox}"'))
def listed_mailbox(env, mailbox):
    env.run(env.client.list_messages(mailbox))


@when(parsers.parse('I delete message {uid:d} in the mailbox "{mailbox}"'))
def delete_in_mailbox(env, uid, mailbox):
    _attempt(env, env.client.delete_message(mailbox, str(uid)))


@when(parsers.parse('I search in the mailbox "{mailbox}"'))
def search_in_mailbox(env, mailbox):
    _attempt(env, env.client.search_messages(mailbox, subject="Meddelande"))


@when(parsers.parse('I list the emails in "{mailbox}"'))
def list_in_mailbox(env, mailbox):
    _attempt(env, env.client.list_messages(mailbox))


@then(parsers.parse('I should get an error saying that the mailbox "{mailbox}" does not exist'))
def error_mailbox_missing(env, mailbox):
    assert env.error is not None, f"Inget fel, resultat: {env.result!r}"
    assert "finns inte" in str(env.error)
    assert mailbox in str(env.error)


@then("Bridge should not have received any write command")
def no_writes(env):
    # Deletion is UID MOVE to Trash, not STORE: check all writing commands (T5)
    assert env.bridge.writes == []


@then(parsers.parse('a new listing of "{mailbox}" should show {count:d} messages'))
def relist_shows(env, mailbox, count):
    result = env.run(env.client.list_messages(mailbox))
    assert result["total"] == count
    assert len(result["messages"]) == count


@given("Bridge refuses the login")
def bridge_refuses_login(env):
    env.bridge.login_reply = "NO"


@given("Bridge does not answer the login")
def bridge_ignores_login(env):
    env.bridge.hang.add("LOGIN")


@given("Bridge answers the login only after a while")
def bridge_slow_login(env):
    env.bridge.login_delay = 0.2


@when("Bridge has had time to answer the login")
def bridge_answered_login(env):
    env.run(asyncio.sleep(0.3))
    env.bridge.login_delay = 0.0


@when("Bridge accepts the login again")
def bridge_accepts_login(env):
    env.bridge.login_reply = "OK"


@when("Bridge answers the login again")
def bridge_answers_login(env):
    env.bridge.hang.discard("LOGIN")


@when("the call is cancelled during the login")
def cancel_during_login(env):
    async def go():
        task = asyncio.ensure_future(env.client.list_messages("INBOX"))
        await asyncio.sleep(0.1)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    env.run(go())


@then("I should get an error saying that the login failed")
def error_login_failed(env):
    assert env.error is not None, f"Inget fel, resultat: {env.result!r}"
    assert "Inloggningen" in str(env.error)


@then("I should get a timeout error")
def error_timeout(env):
    assert isinstance(env.error, (asyncio.TimeoutError, TimeoutError)), repr(env.error)
    assert str(env.error), "Timeoutfelet ska ha ett begripligt meddelande"


@then(parsers.parse("the listing should show {count:d} messages"))
def listing_shows(env, count):
    assert env.error is None, repr(env.error)
    assert env.result["total"] == count


@given(parsers.parse('Bridge never answers "{command}"'))
def bridge_never_answers(env, command):
    env.bridge.hang.add(command)


@when(parsers.parse('I move message {uid:d} from "{mailbox}" to "{target}"'))
def move_message(env, uid, mailbox, target):
    _attempt(env, env.client.move_message(mailbox, str(uid), target))


@when(parsers.parse('I list the emails in "{mailbox}" {times:d} times'))
def list_many_times(env, mailbox, times):
    for _ in range(times):
        _attempt(env, env.client.list_messages(mailbox))


@then(parsers.parse("Bridge should have at most {count:d} open connection"))
def bridge_open_connections(env, count):
    env.run(asyncio.sleep(0.05))  # let the server notice closed sockets
    assert env.bridge.open_connections <= count, (
        f"{env.bridge.open_connections} öppna av {env.bridge.total_connections} totalt"
    )


@given("Bridge is not running")
def bridge_not_running(env):
    env.run(env.bridge.stop())


@when("Bridge is restarted")
def bridge_restarts(env):
    env.bridge.drop_connections()
    env.run(asyncio.sleep(0.05))  # let the client see that the connection has closed


@then("I should get an error saying that Bridge cannot be reached")
def error_bridge_unreachable(env):
    assert isinstance(env.error, ConnectionError), repr(env.error)
    assert "Kan inte nå ProtonMail Bridge" in str(env.error)
    assert str(env.bridge.port) in str(env.error)


@then(parsers.parse("the call should have taken under {ms:d} ms"))
def call_was_fast(env, ms):
    assert env.elapsed * 1000 < ms, f"tog {env.elapsed * 1000:.0f} ms"


@given("Bridge rejects the search")
def bridge_rejects_search(env):
    env.bridge.search_reply = "BAD"


@when(parsers.parse('I ask for the status of the mailbox "{mailbox}"'))
def status_of_mailbox(env, mailbox):
    _attempt(env, env.client.get_mailbox_status(mailbox))


@then("I should get an error saying that the search failed")
def error_search_failed(env):
    assert env.error is not None, f"Inget fel, resultat: {env.result!r}"
    assert "Sökningen misslyckades" in str(env.error)
