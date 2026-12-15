"""BDD: the high-water mark for new email cannot be poisoned (ny-mejl, security review)."""
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools import new_mail
from tests.features.ny_mejl.conftest import run

scenarios("ny_mejl_vattenmarke.feature")


@given("I have called check_new_emails for INBOX")
def checked(env):
    env.result = run(env, new_mail.check_new_emails(env.ctx, mailbox="INBOX"))


@when(parsers.parse('I call check_new_emails for "{mailbox}" with since_uid "{uid}"'))
def check_other(env, mailbox, uid):
    run(env, new_mail.check_new_emails(env.ctx, mailbox=mailbox, since_uid=uid))


@then(parsers.parse("the high-water mark for INBOX should be UID {uid:d}"))
def mark_is(env, uid):
    assert env.app.watcher.marks["INBOX"][1] == uid
    assert env.result["timed_out"] is True
