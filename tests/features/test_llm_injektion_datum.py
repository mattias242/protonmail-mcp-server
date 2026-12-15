"""BDD: date_iso in get_email and the listings (llm-injektion)."""
import asyncio

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.imap_client import _parse_fetch_metadata
from protonmail_mcp.tools.messages import get_email

scenarios("llm_injektion_datum.feature")


@given(parsers.parse('an email with the date "{date}"'), target_fixture="raw")
def mail_dated(mock_ctx, date):
    raw = f"From: a@b.se\r\nDate: {date}\r\n\r\nx\r\n".encode()
    mock_ctx.request_context.lifespan_context.imap.get_message.return_value = raw
    return raw


@given(parsers.parse('an IMAP page with an email dated "{date}"'), target_fixture="fetch_lines")
def imap_page(date):
    header = f"From: a@b.se\r\nDate: {date}\r\n\r\n".encode()
    return [b"* 1 FETCH (UID 3 FLAGS () BODY[HEADER] {%d}" % len(header), bytearray(header), b")"]


@when("I fetch the email with get_email", target_fixture="result")
def fetch(mock_ctx, raw):
    return asyncio.run(get_email(mock_ctx, uid="1", mailbox="INBOX"))


@when("the page's metadata is parsed", target_fixture="listing")
def parse_page(fetch_lines):
    return _parse_fetch_metadata(fetch_lines)


@then(parsers.parse('date_iso should be "{iso}"'))
def iso_is(result, iso):
    assert result["date_iso"] == iso


@then("date_iso should be null")
def iso_null(result):
    assert result["date_iso"] is None


@then(parsers.parse('the raw date should be "{date}"'))
def raw_date(result, date):
    assert result["date"] == date


@then(parsers.parse('the listing\'s date_iso should be "{iso}"'))
def listing_iso(listing, iso):
    assert listing[0]["date_iso"] == iso
