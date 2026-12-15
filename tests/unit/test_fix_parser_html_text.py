"""HTML → text (K5)."""
import pytest

from protonmail_mcp.html_text import html_to_text
from tests.tidsmatning import assert_linear


@pytest.mark.parametrize(
    "html, expected",
    [
        # style/script/head do not leak
        ("<html><head><title>T</title><style>p{color:red}</style></head>"
         "<body><p>Hej</p><script>alert(1)</script></body></html>", "Hej"),
        # entiteter avkodas, &nbsp; blir blanksteg
        ("<p>&amp; &lt;b&gt;&nbsp;x &#229; &auml;</p>", "& <b> x å ä"),
        # blockelement ger radbrytningar
        ("<p>A</p><p>B</p>", "A\n\nB"),
        ("A<br>B<br/>C", "A\nB\nC"),
        ("<div>A</div><div>B</div>", "A\nB"),
        ("<h1>Rubrik</h1>Text", "Rubrik\n\nText"),
        ("<ul><li>a</li><li>b</li></ul>", "- a\n- b"),
        ("<table><tr><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>", "a b\nc"),
        # '>' in an attribute value does not leak
        ('<a title="a>b" href="x">länk</a>', "länk"),
        # MSO-villkorskommentarer
        ("<!--[if mso]><p>Bara Outlook</p><![endif]--><p>Alla</p>", "Alla"),
        # whitespace in the source is collapsed
        ("<p>  många\n   blanksteg  </p>", "många blanksteg"),
        # pre keeps line breaks
        ("<pre>rad 1\n  rad 2</pre>", "rad 1\n  rad 2"),
        # blockquote becomes a quote that stripped can remove
        ("<p>Svar</p><blockquote><p>Citat</p><blockquote>Djupare</blockquote></blockquote>",
         "Svar\n\n> Citat\n>\n> > Djupare"),
        # head without </head> does not lose the rest of the email
        ("<head><style>x{}</style><body><p>Text</p>", "Text"),
        # the signature separator is kept
        ("Hej<br>-- <br>Namn", "Hej\n-- \nNamn"),
        ("", ""),
        ("bara text", "bara text"),
    ],
)
def test_html_to_text(html, expected):
    assert html_to_text(html) == expected


def test_large_input_is_fast():
    import time

    html = "<div><p>" + "ord " * 50_000 + "</p></div>" * 2_000
    start = time.perf_counter()
    html_to_text(html)
    assert time.perf_counter() - start < 2


class TestHostileHtml:
    """Given hostile HTML in an incoming email
    When it is turned into text
    Then it takes linear time and the output grows no more than the input."""

    def test_many_inline_fragments_on_one_line_is_linear(self):
        # A long line of inline fragments: with str += it becomes quadratic.
        # The time is compared between n and 4n instead of against an absolute limit,
        # which failed on slow CI machines despite linear code. 100 characters per
        # fragment make a quadratic copying of the line show (≈ 18×).
        fragment = "<b>" + "x" * 100 + "</b> "
        assert_linear(html_to_text, lambda n: fragment * n, 10_000)

    def test_deep_blockquote_nesting_does_not_amplify(self):
        html = "<blockquote>x<br>" * 5_000
        assert len(html_to_text(html)) <= 10 * len(html)

    def test_quote_prefix_is_capped(self):
        html = "<blockquote>" * 50 + "djupt"
        line = html_to_text(html)
        assert line.endswith("djupt") and line.count(">") < 50
