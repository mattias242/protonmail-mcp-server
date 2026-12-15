"""BDD: a UIDVALIDITY change that the watcher detects (G4I-4)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools import new_mail
from tests.features.efterfix_idle.conftest import eventually, run, start_watcher, wait_watching

scenarios("efterfix_idle_uidvalidity.feature")


@given(parsers.parse("the server watches INBOX and tries again after {seconds:f} seconds"))
def watching(env, seconds):
    async def sleep(delay):
        env.delays.append(delay)
        await asyncio.sleep(seconds)

    start_watcher(env, sleep=sleep)
    wait_watching(env)


def _seen(env, subject):
    return subject in [m["subject"] for m in env.watcher.recent_events("INBOX")]


@given(parsers.parse('an email with the subject "{subject}" has arrived and been shown by check_new_emails'))
def shown_before(env, subject):
    env.fake.deliver("INBOX", subject=subject)
    eventually(env, lambda: _seen(env, subject), what=f"mejlet {subject!r}")
    result = run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX"))
    assert [m["subject"] for m in result["messages"]] == [subject]


def _outage(env, subjects):
    env.connections_before_restart = env.fake.connections_total

    def during():
        box = env.fake.boxes["INBOX"]
        env.fake.renumber("INBOX", uidvalidity=2, uids=[100 + i for i in range(len(box.messages))])
        for subject in subjects:
            env.fake.deliver("INBOX", subject=subject)

    run(env, env.fake.outage(during))


@when(parsers.parse(
    'Bridge is down for a while, renumbers INBOX and emails with the subjects "{subjects}" arrive meanwhile'
))
def outage_with_mail(env, subjects):
    _outage(env, subjects.split(","))


@when("Bridge is down for a while and renumbers INBOX")
def outage_without_mail(env):
    _outage(env, [])


@when("the watcher has reconnected")
def reconnected(env):
    eventually(env, lambda: env.fake.connections_total > env.connections_before_restart
               and env.watcher.is_watching("INBOX") and env.watcher.uidvalidity("INBOX") == 2,
               what="återanslutningen")


@when(parsers.parse('an email with the subject "{subject}" arrives in INBOX and the watcher has seen it'))
def deliver_seen(env, subject):
    env.fake.deliver("INBOX", subject=subject)
    eventually(env, lambda: _seen(env, subject), what=f"mejlet {subject!r}")


@when(parsers.parse("I wait for new emails in INBOX for at most {timeout:d} seconds"))
def wait(env, timeout):
    env.result = run(env, new_mail.wait_for_new_email(env.ctx, mailbox="INBOX", timeout_seconds=timeout))


@then(parsers.parse('the response should contain the emails with the subjects "{subjects}"'))
def has_subjects(env, subjects):
    assert env.error is None, env.error
    assert [m["subject"] for m in env.result["messages"]] == subjects.split(","), env.result


@then("the response should have no note")
def no_note(env):
    assert env.result["note"] is None, env.result["note"]
