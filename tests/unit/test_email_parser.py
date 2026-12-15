"""Tester for email_parser.py."""
import pytest

from protonmail_mcp.email_parser import (
    decode_header_value,
    extract_addresses,
    get_attachments,
    parse_email,
)


class TestParseEmailPlainText:
    """parse_email() with a plain-text email."""

    def test_subject(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert result["subject"] == "Test subject"

    def test_from(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert result["from"] == "sender@example.com"

    def test_to(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert result["to"] == ["recipient@example.com"]

    def test_body_plain(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert "Hello world!" in result["body_plain"]

    def test_body_html_empty(self, sample_raw_email):
        result = parse_email(sample_raw_email, body_format="full")  # efterfix-rensning (F3): HTML only in full
        assert result["body_html"] == ""
        assert parse_email(sample_raw_email)["has_html"] is False


    def test_headers_are_json_serializable(self, sample_raw_email):
        import json
        result = parse_email(sample_raw_email)
        json.dumps(result["headers"])  # crashes if Header objects are left


class TestParseEmailHtml:
    """parse_email() with an HTML-only email."""

    def test_body_plain_fallback_from_html(self, sample_html_email):
        """With the default body_format='text' the HTML is stripped as a fallback."""
        result = parse_email(sample_html_email)
        assert "Hello!" in result["body_plain"]
        assert "<p>" not in result["body_plain"]

    def test_body_html_contains_html(self, sample_html_email):
        result = parse_email(sample_html_email, body_format="full")  # efterfix-rensning (F3): HTML only in full
        assert "<html>" in result["body_html"]
        assert "<p>Hello!</p>" in result["body_html"]


class TestParseEmailMultipart:
    """parse_email() with a multipart email."""

    def test_body_plain_populated(self, sample_multipart_email):
        result = parse_email(sample_multipart_email)
        assert "Plain text" in result["body_plain"]

    def test_body_html_populated(self, sample_multipart_email):
        result = parse_email(sample_multipart_email, body_format="full")  # efterfix-rensning (F3): HTML only in full
        assert "<p>HTML</p>" in result["body_html"]

    def test_multiple_to(self, sample_multipart_email):
        result = parse_email(sample_multipart_email)
        assert len(result["to"]) == 2
        assert "a@b.com" in result["to"]
        assert "c@d.com" in result["to"]

    def test_cc_parsed(self, sample_multipart_email):
        result = parse_email(sample_multipart_email)
        assert len(result["cc"]) == 1
        assert "e@f.com" in result["cc"]


class TestDecodeHeaderValue:
    """decode_header_value() with various input."""

    def test_plain_string(self):
        assert decode_header_value("Hello") == "Hello"

    def test_none_returns_empty(self):
        assert decode_header_value(None) == ""

    def test_empty_string_returns_empty(self):
        assert decode_header_value("") == ""

    def test_rfc2047_encoded(self):
        encoded = "=?utf-8?B?SMOkbHNuaW5nYXI=?="
        result = decode_header_value(encoded)
        assert result == "H\u00e4lsningar"

    def test_header_object_is_serializable(self):
        import email.header
        h = email.header.Header("Hej v\u00e4rlden")
        result = decode_header_value(h)
        assert isinstance(result, str)
        assert "Hej" in result


class TestExtractAddresses:
    """extract_addresses() with various formats."""

    def test_name_and_email(self):
        result = extract_addresses("John Doe <john@example.com>")
        assert len(result) == 1
        assert "John Doe <john@example.com>" in result[0]

    def test_email_only(self):
        result = extract_addresses("john@example.com")
        assert result == ["john@example.com"]

    def test_none_returns_empty(self):
        assert extract_addresses(None) == []

    def test_multiple_addresses(self):
        result = extract_addresses("a@b.com, c@d.com")
        assert len(result) == 2


class TestGetAttachments:
    """get_attachments() tester."""

    def test_no_attachments(self, sample_raw_email):
        import email as email_mod
        msg = email_mod.message_from_bytes(sample_raw_email)
        result = get_attachments(msg)
        assert result == []

    def test_no_attachments_multipart(self, sample_multipart_email):
        import email as email_mod
        msg = email_mod.message_from_bytes(sample_multipart_email)
        result = get_attachments(msg)
        assert result == []


class TestParseEmailEdgeCases:
    """Error handling and edge cases."""

    def test_empty_bytes_no_crash(self):
        result = parse_email(b"")
        assert isinstance(result, dict)
        assert result["subject"] == ""
        assert result["body_plain"] == ""

    def test_message_id(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert result["message_id"] == "<test-id@example.com>"

    def test_attachments_empty_for_plain(self, sample_raw_email):
        result = parse_email(sample_raw_email)
        assert result["attachments"] == []

    def test_corrupt_mime_data(self):
        """Corrupt MIME data (garbage bytes) must not crash."""
        garbage = b"\x80\x81\x82\xff\xfe\x00\x01random garbage data"
        result = parse_email(garbage)
        assert isinstance(result, dict)
        assert "subject" in result
        assert "body_plain" in result

    def test_unknown_charset(self):
        """A message with an unknown charset must be handled without a crash."""
        raw = (
            "From: sender@example.com\r\n"
            "To: recipient@example.com\r\n"
            "Subject: Unknown charset\r\n"
            "Content-Type: text/plain; charset=unknown-8bit\r\n"
            "\r\n"
            "Some content\r\n"
        ).encode("utf-8")
        result = parse_email(raw)
        assert isinstance(result, dict)
        # Must parse without a crash — the body can be empty or contain data
        assert "body_plain" in result

    def test_multipart_without_text_plain(self):
        """Multipart without text/plain — body_plain falls back to the HTML."""
        raw = (
            "From: sender@example.com\r\n"
            "To: recipient@example.com\r\n"
            "Subject: HTML only multipart\r\n"
            "MIME-Version: 1.0\r\n"
            'Content-Type: multipart/alternative; boundary="bnd"\r\n'
            "\r\n"
            "--bnd\r\n"
            "Content-Type: text/html; charset=utf-8\r\n"
            "\r\n"
            "<p>Only HTML here</p>\r\n"
            "--bnd--\r\n"
        ).encode("utf-8")
        result = parse_email(raw)
        assert "Only HTML here" in result["body_plain"]
        assert "<p>" not in result["body_plain"]
        # efterfix-rensning (F3): HTML only in full
        assert result["body_html"] is None and result["has_html"] is True
        assert "<p>Only HTML here</p>" in parse_email(raw, body_format="full")["body_html"]


class TestBodyFormatAndMaxLength:
    """Tests for the body_format and max_length parameters."""

    def test_body_format_text_default(self, sample_raw_email):
        """text mode (the default) returns plain text."""
        result = parse_email(sample_raw_email)
        assert "Hello world!" in result["body_plain"]

    def test_body_format_full_no_truncation(self, sample_raw_email):
        """full ignorerar max_length — returnerar hela body."""
        result = parse_email(sample_raw_email, body_format="full", max_length=5)
        # full must not truncate whatever max_length is
        assert "Hello world!" in result["body_plain"]
        assert "[..." not in result["body_plain"]

    def test_body_format_stripped_removes_quotes(self):
        """Lines starting with > are removed in stripped mode."""
        raw = (
            "From: sender@example.com\r\n"
            "To: recipient@example.com\r\n"
            "Subject: Reply\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "\r\n"
            "My reply\r\n"
            "> Original message\r\n"
            "> Another quoted line\r\n"
        ).encode("utf-8")
        result = parse_email(raw, body_format="stripped", max_length=None)
        assert "My reply" in result["body_plain"]
        assert "Original message" not in result["body_plain"]
        assert "Another quoted line" not in result["body_plain"]

    def test_body_format_stripped_removes_signature(self):
        """The signature block after '-- ' is removed in stripped mode."""
        raw = (
            "From: sender@example.com\r\n"
            "To: recipient@example.com\r\n"
            "Subject: Signed\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "\r\n"
            "Main content\r\n"
            "-- \r\n"
            "John Doe\r\n"
            "Company Inc.\r\n"
        ).encode("utf-8")
        result = parse_email(raw, body_format="stripped", max_length=None)
        assert "Main content" in result["body_plain"]
        assert "John Doe" not in result["body_plain"]
        assert "Company Inc." not in result["body_plain"]

    def test_max_length_truncates_with_hint(self, sample_raw_email):
        """Truncation adds '[...N characters remaining]'."""
        result = parse_email(sample_raw_email, body_format="text", max_length=5)
        assert len(result["body_plain"]) > 5  # inkl. hint
        assert "[..." in result["body_plain"]
        assert "characters remaining]" in result["body_plain"]

    def test_max_length_none_no_truncation(self, sample_raw_email):
        """max_length=None → ingen trunkering."""
        result = parse_email(sample_raw_email, body_format="text", max_length=None)
        assert "Hello world!" in result["body_plain"]
        assert "[..." not in result["body_plain"]

    def test_body_format_text_strips_html_fallback(self, sample_html_email):
        """No plain text part → strip the HTML tags and return text."""
        result = parse_email(sample_html_email, body_format="text", max_length=None)
        assert "Hello!" in result["body_plain"]
        assert "<p>" not in result["body_plain"]
        assert "<html>" not in result["body_plain"]


class TestHeaderNewlineSanitizing:
    """Decoded headers must never contain CR/LF.

    Given an email whose header is an RFC 2047 encoded word that hides CRLF
    When the header is decoded
    Then the line breaks are replaced, so that the value cannot smuggle in new headers
    if it is reused in a reply (e.g. References).
    """

    @staticmethod
    def _encoded(text: bytes) -> str:
        import base64
        return f"=?utf-8?b?{base64.b64encode(text).decode()}?="

    def test_decode_header_value_strips_crlf(self):
        value = self._encoded(b"<a@b>\r\nBcc: attacker@evil.example")
        result = decode_header_value(value)
        assert "\r" not in result
        assert "\n" not in result

    @pytest.mark.parametrize(
        "sep",
        ["\r\n", "\n", "\r", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"],
    )
    def test_decode_header_value_strips_all_line_boundaries(self, sep):
        value = self._encoded(f"<a@b>{sep}Bcc: attacker@evil.example".encode())
        result = decode_header_value(value)
        assert result.splitlines() == [result]

    @pytest.mark.parametrize("value", ["abc\n", "abc\r\n", "abc\u2028"])
    def test_trailing_line_break_is_removed(self, value):
        assert decode_header_value(value) == "abc"

    def test_parse_email_headers_contain_no_crlf(self):
        evil = self._encoded(b"<a@b>\r\nBcc: attacker@evil.example")
        raw = (
            "From: x@y.se\r\nTo: me@proton.me\r\nSubject: hi\r\n"
            f"Message-ID: <m1@y.se>\r\nReferences: {evil}\r\n\r\nbody\r\n"
        ).encode()
        result = parse_email(raw)
        for value in result["headers"].values():
            assert "\r" not in value and "\n" not in value


class TestHeaderDecodingPerformance:
    """Given a header with a very long run of spaces (a hostile email)
    When it is decoded
    Then it takes linear time — no ReDoS that locks the server."""

    def test_long_whitespace_run_is_linear(self):
        import time
        start = time.perf_counter()
        decode_header_value(" " * 200_000 + "x")
        decode_header_value(" " * 100_000 + "\r\n" + " " * 100_000 + "x")
        assert time.perf_counter() - start < 0.5
