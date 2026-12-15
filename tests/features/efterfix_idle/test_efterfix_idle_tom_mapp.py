"""BDD: the tools and the watcher in an empty mailbox (G4I-3)."""
import time

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools import new_mail
from tests.features.efterfix_idle.conftest import eventually, run, start_watcher, wait_watching

scenarios("efterfix_idle_tom_mapp.feature")


@given(parsers.parse('Bridge has the empty mailbox "{empty}" and the mailbox "{other}" with the email {uid:d}'))
def boxes(env, empty, other, uid):
    env.fake.add_box(empty, [])
    env.fake.add_box(other, [uid])


@given("the server only watches INBOX")
def watch_inbox(env):
    start_watcher(env, mailboxes="INBOX")
    wait_watching(env)


@given(parsers.parse('the server watches "{mailbox}"'))
def watch_box(env, mailbox):
    start_watcher(env, mailboxes=mailbox)
    wait_watching(env, mailbox)


@given(parsers.parse('check_new_emails has been called for "{mailbox}"'))
def checked(env, mailbox):
    run(env, new_mail.check_new_emails(env.ctx, mailbox=mailbox))


@when(parsers.parse('I call check_new_emails for "{mailbox}"'))
def check(env, mailbox):
    env.error = None
    try:
        env.result = run(env, new_mail.check_new_emails(env.ctx, mailbox=mailbox))
    except Exception as exc:  # noqa: BLE001 — scenariot kontrollerar felet
        env.error = exc


@when(parsers.parse('I wait for new emails in "{mailbox}" for at most {timeout:d} seconds'))
def wait(env, mailbox, timeout):
    env.monkeypatch.setattr(new_mail, "POLL_INTERVAL", 0.2)
    begin = time.monotonic()
    try:
        env.result = run(env, new_mail.wait_for_new_email(env.ctx, mailbox=mailbox, timeout_seconds=timeout))
    except Exception as exc:  # noqa: BLE001
        env.error = exc
    env.elapsed = time.monotonic() - begin


@when(parsers.parse('an email arrives in "{mailbox}" and is moved away before the watcher has time to search'))
def deliver_and_vanish(env, mailbox):
    searches = len([1 for _, line in env.fake.commands if "UID SEARCH" in line.upper()])
    uid = env.fake.deliver(mailbox, subject="Filtreras bort")
    env.fake.remove(mailbox, uid)
    eventually(env, lambda: len([1 for _, line in env.fake.commands if "UID SEARCH" in line.upper()])
               > searches, what="bevakningens sökning")


@when(parsers.parse('an email with the subject "{subject}" arrives in "{mailbox}"'))
def deliver(env, subject, mailbox):
    env.fake.deliver(mailbox, subject=subject)


@when(parsers.parse('email {uid:d} is moved out of "{mailbox}"'))
def vanish(env, uid, mailbox):
    env.fake.remove(mailbox, uid)


@when("Bridge is restarted")
def restart(env):
    env.connections_before_restart = env.fake.connections_total
    run(env, env.fake.drop_all())


@then("the wait should have timed out without an error")
def timed_out(env):
    assert env.error is None, env.error
    assert env.result["timed_out"] is True
    assert env.result["messages"] == []


@then(parsers.parse('the watcher should still watch "{mailbox}" without errors'))
def still_watching(env, mailbox):
    run(env, __import__("asyncio").sleep(0.3))
    assert env.watcher.status(mailbox)["last_error"] is None
    assert env.watcher.is_watching(mailbox)


@then(parsers.parse('the event queue for "{mailbox}" should contain the email with the subject "{subject}"'))
def queue_has(env, mailbox, subject):
    eventually(env, lambda: subject in [m["subject"] for m in env.watcher.recent_events(mailbox)],
               timeout=2, what=f"mejlet {subject!r} i kön")


@then(parsers.parse('the watcher should have reconnected to "{mailbox}" without errors'))
def reconnected(env, mailbox):
    eventually(env, lambda: env.fake.connections_total > env.connections_before_restart
               and env.watcher.is_watching(mailbox), timeout=4, what="återanslutningen")
    assert env.watcher.status(mailbox)["last_error"] is None
