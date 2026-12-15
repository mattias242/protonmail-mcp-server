"""_parse_headers: whitespace in the middle of a value must not give quadratic time (S5).

The pattern \\s*\\r?\\n\\s* tries from every space in a long run without
a line break: 100,000 spaces took 50 s. The existing test with
spaces right after the colon did not catch it, since the email parser
already removes leading whitespace.
"""
import time

from protonmail_mcp.imap_client import _parse_headers


def test_blanks_inside_value_are_linear():
    raw = b"Subject: a" + b" " * 30_000 + b"b\r\n"
    start = time.perf_counter()
    result = _parse_headers(raw)
    assert time.perf_counter() - start < 0.5
    assert result["subject"] == "a" + " " * 30_000 + "b"


def test_folding_still_joins_with_one_space():
    raw = b"Subject: Hej  \r\n \t  du\r\n   \r\n  dar\r\nTo: x@y.se\r\n"
    assert _parse_headers(raw)["subject"] == "Hej du dar"
