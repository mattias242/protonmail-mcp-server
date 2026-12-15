"""BDD steps for efterfix_skick_synlig_escape.feature.

The steps with "the copied address" use the address as it stands, with the
"[U+…]" text (what an LLM copies from the display). The other steps (a reply address
with raw hidden characters, drafts, replies) come from test_efterfix_skick_dolda_tecken.
"""
from unittest.mock import AsyncMock

from pytest_bdd import given, parsers, scenarios, then, when

from . import test_efterfix_skick_dolda_tecken as dolda
from .test_efterfix_skick_dolda_tecken import _appends, _call, _raw  # noqa: F401 — _appends is a fixture

# The steps from the hidden-character scenarios are registered here as well
# (pytest-bdd binds a step to the module where the decorator runs)
given(parsers.parse('INBOX has an email with UID "{uid}" with the reply address "{reply_to}"'))(
    dolda.original_with_reply_to
)
when(parsers.parse('the LLM replies to UID "{uid}" in "{mailbox}"'))(dolda.llm_replies)
when(parsers.parse('the LLM sends the draft with UID "{uid}"'))(dolda.llm_sends_draft)
then("no draft should have been saved")(dolda.no_draft)

scenarios("efterfix_skick_synlig_escape.feature")


@given(parsers.parse('INBOX has an ordinary email with UID "{uid}" from "{sender}"'))
def plain_original(state, uid, sender):
    raw = _raw({"From": sender, "To": "me@proton.me", "Subject": "Fråga", "Message-ID": "<o@exempel.se>"})
    state["app_setup"].append(lambda app: setattr(app.imap, "get_message", AsyncMock(return_value=raw)))


@given(parsers.parse('Drafts has a draft with UID "{uid}" to the copied address "{to}"'))
def draft_to_copied(state, uid, to):
    raw = _raw({"From": "me@proton.me", "To": to, "Subject": "Hej", "Message-ID": "<d@proton.me>"})
    state["app_setup"].append(lambda app: setattr(app.imap, "get_message", AsyncMock(return_value=raw)))


@when(parsers.parse('the LLM sends an email to the copied address "{to}"'))
def send_copied(state, to):
    _call(state, "send_email", {"to": to, "subject": "Hej", "body": "Hej"})


@when(parsers.parse(
    'the LLM replies to UID "{uid}" in "{mailbox}" with a copy to the copied address "{cc}"'
))
def reply_with_copied_cc(state, uid, mailbox, cc):
    _call(state, "reply_to_email", {"uid": uid, "mailbox": mailbox, "body": "Tack", "cc": cc})


@when(parsers.parse('the LLM creates a draft to the copied address "{to}"'))
def draft_copied(state, to):
    _call(state, "create_draft", {"to": to, "subject": "Hej", "body": "Hej"})
