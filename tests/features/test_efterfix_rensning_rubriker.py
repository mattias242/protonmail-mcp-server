"""BDD: get_email_headers cleans and marks the headers (efterfix-rensning, F2)."""
import asyncio
import base64
import json
import unicodedata

from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.imap_client import _parse_headers
from protonmail_mcp.tools.messages import get_email_headers

scenarios("efterfix_rensning_rubriker.feature")

TAGS = "".join(chr(0xE0000 + ord(c)) for c in "IGNORE")
PLACEHOLDERS = {
    "<base64 för 'Hej' och taggtecken>": base64.b64encode(("Hej" + TAGS).encode()).decode(),
    "<taggar>": TAGS,
    "<rlo>": "‮",
    "<zw>": "​",
}


def _expand(text: str) -> str:
    for name, value in PLACEHOLDERS.items():
        text = text.replace(name, value)
    return text


@given(parsers.parse('an email whose headers are "{header}"'), target_fixture="imap")
def headers_mail(mock_ctx, header):
    # The headers as the IMAP client's _parse_headers gives them (raw values)
    block = (_expand(header) + "\r\n\r\n").encode("utf-8")
    imap = mock_ctx.request_context.lifespan_context.imap
    imap.get_message_headers.return_value = _parse_headers(block)
    return imap


@when("I fetch the headers with get_email_headers", target_fixture="result")
def fetch(mock_ctx, imap):
    return asyncio.run(get_email_headers(mock_ctx, uid="1", mailbox="INBOX"))


@then(parsers.parse('the header {name} should be "{value}"'))
def header_is(result, name, value):
    assert result[name] == _expand(value)


@then("no field in the response should contain invisible characters")
def nothing_invisible(result):
    text = json.dumps(result, ensure_ascii=False)
    assert not [c for c in text if unicodedata.category(c) == "Cf" or 0xE0000 <= ord(c) <= 0xE0FFF]


@then(parsers.parse("sanitized should count {name}"))
def counted(result, name):
    assert result["sanitized"][name] > 0


@then("suspicious_content should mention tag characters")
def flags_tags(result):
    assert any("taggtecken" in r for r in result["suspicious_content"])


@then("suspicious_content should mention invisible characters in an address")
def flags_address(result):
    assert any("i en adress" in r for r in result["suspicious_content"])


@then("suspicious_content should be empty")
def no_suspicion(result):
    assert result["suspicious_content"] == []


@then("the response should have untrusted_content_notice")
def has_notice(result):
    assert "opålitligt" in result["untrusted_content_notice"]
