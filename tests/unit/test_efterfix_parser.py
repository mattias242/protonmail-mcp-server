"""Findings from the review after the bug fixes (efterfix-parser)."""
import email.header
import time

import pytest

from protonmail_mcp.email_parser import decode_header_value
from tests.tidsmatning import assert_linear


def _stdlib(value: str) -> str:
    return str(email.header.make_header(email.header.decode_header(value)))


class TestRfc2047IsLinear:
    """S1. Given a header with thousands of unterminated encoded words
    When it is decoded
    Then it takes linear time (the limit is hundreds of times above the
    fixed code's time, so the test is not flaky), and the text is left untouched."""

    @pytest.mark.parametrize(
        "value",
        [
            "\r\n ".join(["=?a?q?x" * 128] * 200),  # vikta rader, ~175 KB
            "=?a?q?x" * 25_000,  # a single long line, ~175 KB
            "\r\n ".join(["=?utf-8?b?QUJD" * 100] * 200),
            "=?" * 80_000,
        ],
        ids=["vikta-q", "en-rad-q", "vikta-b", "bara-start"],
    )
    def test_unterminated_encoded_words_are_fast(self, value):
        start = time.perf_counter()
        result = decode_header_value(value)
        elapsed = time.perf_counter() - start
        assert elapsed < 1, f"tog {elapsed:.2f} s"
        assert result.replace(" ", "") == "".join(value.split())

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("=?utf-8?q?R=C3=A4ksm=C3=B6rg=C3=A5s?=", "Räksmörgås"),
            ("=?UTF-8?B?w6XDpMO2?=", "åäö"),
            ("=?utf-8?b?w6XDpMO2?=\r\n =?utf-8?b?w6XDpMO2?=", "åäöåäö"),
            ("=?iso-8859-1?q?f=F6r?= =?iso-8859-1?q?_dig?=", "för dig"),
            ("Re: =?utf-8?q?m=C3=B6te?= idag", "Re: möte idag"),
            ("=?utf-8?q?Kommer_du=3F?=", "Kommer du?"),
            # an unencoded '?' last in a Q word, as some clients send
            ("=?utf-8?q?Kommer_du??=", "Kommer du?"),
            # a character split between two words
            ("=?utf-8?b?w6U=?= =?utf-8?b?w6Q=?=", "åä"),
            ("=?utf-8?q?=C3?= =?utf-8?q?=A5?=", "å"),
            # two words without whitespace between them
            ("=?utf-8?q?a?==?utf-8?q?b?=", "ab"),
            # a broken word is left as text
            ("=?utf-8?q?ok?= =?a?q?x", "ok =?a?q?x"),
            ("100% =?x", "100% =?x"),
            ("Fråga? Svar?=", "Fråga? Svar?="),
        ],
    )
    def test_encoded_words_decode_as_before(self, value, expected):
        assert decode_header_value(value) == expected

    @pytest.mark.parametrize(
        "value",
        [
            "=?utf-8?q?R=C3=A4ksm=C3=B6rg=C3=A5s?=",
            "=?UTF-8?B?w6XDpMO2?= och =?iso-8859-1?q?f=F6r?=",
            "Re: =?utf-8?q?m=C3=B6te?= idag",
            "=?utf-8?q?Kommer_du??=",
            "=?windows-1252?q?=80_?= =?utf-8?b?4oKs?=",
        ],
    )
    def test_matches_stdlib_for_ordinary_headers(self, value):
        assert decode_header_value(value) == _stdlib(value)


class TestQuotedLocalPartKeepsSpaces:
    """F5. Given an address whose quoted local part contains spaces
    When the address header is parsed
    Then the address is unchanged (a reply goes to the right address), while folding
    and whitespace outside quotes are removed and line breaks never
    come along (no recipient injection, see 3beab63/bf3d5c1)."""

    @pytest.mark.parametrize(
        "value, expected",
        [
            ('x <"a b"@x.se>', [("x", '"a b"@x.se')]),
            ('"a b"@x.se', [("", '"a b"@x.se')]),
            ('x <"a\tb"@x.se>', [("x", '"a\tb"@x.se')]),
            ('x <"a\\" b"@x.se>', [("x", '"a\\" b"@x.se')]),
            ('x <"a b"@x.se>, y <c@x.se>', [("x", '"a b"@x.se'), ("y", "c@x.se")]),
            # outside quotes: folding and whitespace removed, as before
            ("x <a.\r\n b@x.se>", [("x", "a.b@x.se")]),
            ("x <a . b@x.se>", [("x", "a.b@x.se")]),
        ],
    )
    def test_parse_addresses(self, value, expected):
        from protonmail_mcp.email_parser import parse_addresses

        assert parse_addresses(value) == expected

    def test_formatted_address_parses_back_to_the_same_address(self):
        from email.utils import getaddresses

        from protonmail_mcp.email_parser import extract_addresses

        formatted = extract_addresses('Anna <"anna svensson"@x.se>')
        assert formatted == ['Anna <"anna svensson"@x.se>']
        assert [a for _, a in getaddresses(formatted)] == ['"anna svensson"@x.se']

    @pytest.mark.parametrize(
        "value",
        [
            'x <"a\r\n b"@x.se>',
            'x <"a\rb"@x.se>',
            'x <"a\nb"@x.se>',
            'x <"a b"@x.se>',
            'x <"a\x85b"@x.se>',
            'x <"a\x0bb"@x.se>',
            'x <"a\\\r\n b"@x.se>',
        ],
    )
    def test_line_breaks_never_survive_in_the_address(self, value):
        from protonmail_mcp.email_parser import extract_addresses, parse_addresses

        for _, addr in parse_addresses(value):
            assert addr.splitlines() == [addr]
        for formatted in extract_addresses(value):
            assert formatted.splitlines() == [formatted]


class TestUnclosedHead:
    """K5. Given HTML where <head> is never closed and <body> is missing
    When it is turned into text
    Then head is closed at the first element or text that does not belong there,
    as in a browser, and the email's content is shown."""

    @pytest.mark.parametrize(
        "markup, expected",
        [
            ("<html><head><meta charset='utf-8'><p>Hej Mattias</p></html>", "Hej Mattias"),
            ("<head><title>x</title>\n<div>Innehåll</div>", "Innehåll"),
            ("<head><title>x</title>Bara text", "Bara text"),
            ("<head><link rel=x><base href=y><table><tr><td>a</td></tr></table>", "a"),
            # what belongs in head is still not shown
            ("<head><title>T</title><style>p{}</style><script>x</script>"
             "<meta name=a><noscript><link rel=b></noscript><p>Text</p>", "Text"),
            ("<head>\n  <title>T</title>\n</head><body>Text</body>", "Text"),
            # a closed head is not affected
            ("<html><head><title>T</title></head><body><p>A</p></body></html>", "A"),
        ],
    )
    def test_html_to_text(self, markup, expected):
        from protonmail_mcp.html_text import html_to_text

        assert html_to_text(markup) == expected

    def test_still_linear(self):
        from protonmail_mcp.html_text import html_to_text

        def make(n):
            return "<head><meta a=b>" + "<p>x</p><title>t</title>" * n

        assert html_to_text(make(50_000)).count("x") == 50_000
        # n against 4n instead of an absolute limit, which failed on slow machines
        assert_linear(html_to_text, make, 6_250)
