"""BDD: the listeners are called without the watcher waiting for them (R4-3)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from tests.features.efterfix_idle.conftest import eventually, run, start_watcher, wait_watching

scenarios("efterfix_idle_lyssnare.feature")


@given("watching INBOX has started with a listener that hangs")
def hanging_listener(env):
    start_watcher(env, renew_seconds=60)
    env.calls, env.cancelled = [], []

    async def hangs(mailbox, messages):
        env.calls.append([m["subject"] for m in messages])
        try:
            await asyncio.Event().wait()  # like a session that has stopped reading
        except asyncio.CancelledError:
            env.cancelled.append(True)
            raise

    env.watcher._listeners.insert(0, hangs)
    wait_watching(env)


@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX and the listener has been called'))
def deliver_and_called(env, subject):
    env.fake.deliver("INBOX", subject=subject)
    eventually(env, lambda: [subject] in env.calls, what="lyssnaranropet")


@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX'))
def deliver(env, subject):
    env.fake.deliver("INBOX", subject=subject)


@when("the watcher is stopped")
def stop(env):
    env.notify_tasks = set(env.watcher._notify_tasks)
    run(env, env.watcher.stop(), timeout=5)


@then("the listener should have been called for both emails")
def called_for_both(env):
    eventually(env, lambda: len(env.calls) == 2, timeout=1, what="två lyssnaranrop")
    assert env.calls == [["Först"], ["Sedan"]]


@then("the listener call should have been cancelled")
def listener_cancelled(env):
    assert env.cancelled == [True]


@then("no watcher tasks or notification tasks should remain")
def nothing_left(env):
    assert env.watcher._tasks == {}
    assert env.watcher._notify_tasks == set()
    assert env.notify_tasks and all(t.done() for t in env.notify_tasks)
