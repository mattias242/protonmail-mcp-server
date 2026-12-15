"""A reply drops display names over 256 characters but keeps the address.

The address parser in email.policy is superlinear in the number of words in
a display name; the original's From can hold thousands of comments, which
parse_addresses turns into a display name of tens of thousands of characters.
SMTPClient parses every recipient with email.policy, so such a name made
test_address_header_with_many_comments_is_cheap flaky on CI.
"""
from __future__ import annotations

import pytest

from protonmail_mcp.tools.reply import (
    _MAX_DISPLAY_NAME_CHARS,
    _format_address,
    build_reply,
    forward_email,
    reply_to_email,
)
from tests.fix_svar_support import KONTO, capture_smtp
from tests.unit.test_fix_svar_reply import _ctx, _raw


def test_limit_is_256():
    assert _MAX_DISPLAY_NAME_CHARS == 256


def test_name_at_the_limit_is_kept():
    name = "N" * 256
    assert _format_address(name, "a@x.se") == f"{name} <a@x.se>"


def test_name_over_the_limit_is_dropped():
    assert _format_address("N" * 257, "a@x.se") == "a@x.se"


def test_name_of_many_words_over_the_limit_is_dropped():
    assert _format_address("a " * 20_000, "a@x.se") == "a@x.se"


@pytest.mark.parametrize("reply_all", [False, True])
async def test_reply_to_and_cc_keep_addresses_without_long_names(reply_all):
    long = "L" * 300
    raw = _raw(
        f"From: {long} <a@x.se>\nTo: {KONTO}, Bob <b@x.se>\nCc: {long} <c@x.se>\nSubject: s"
    )
    with capture_smtp() as cap:
        await reply_to_email(_ctx(raw), mailbox="INBOX", uid="1", body="ok", reply_all=reply_all)
    parsed = cap.parsed
    if reply_all:
        assert str(parsed["To"]) == "a@x.se, Bob <b@x.se>"
        assert str(parsed["Cc"]) == "c@x.se"
        assert sorted(cap.recipients) == ["a@x.se", "b@x.se", "c@x.se"]
    else:
        assert str(parsed["To"]) == "a@x.se"
        assert cap.recipients == ["a@x.se"]


async def test_reply_draft_drops_long_name_too():
    raw = _raw(f"From: a@x.se {'(a)' * 16_600}\nTo: {KONTO}\nSubject: s")
    app = _ctx(raw).request_context.lifespan_context
    fields = await build_reply(app, uid="1", mailbox="INBOX", body="ok")
    assert fields["to"] == ["a@x.se"]


async def test_forward_attribution_drops_long_name():
    raw = _raw(f"From: {'L' * 300} <a@x.se>\nTo: {KONTO}\nSubject: s", body="hej\r\n")
    with capture_smtp() as cap:
        await forward_email(_ctx(raw), mailbox="INBOX", uid="1", to="b@x.se")
    text = cap.parsed.get_body(("plain",)).get_content()
    assert "From: a@x.se" in text.splitlines()
    assert "L" * 300 not in text
