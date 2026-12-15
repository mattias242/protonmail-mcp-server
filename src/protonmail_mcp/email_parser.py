import binascii
import codecs
import email
import email.header
import email.quoprimime
import email.utils
import html
import re
from datetime import timezone
from email.message import Message
from typing import Any

from . import i18n
from .html_text import HtmlText, html_to_text, html_to_text_report
from .sanitize import (
    UNTRUSTED_CONTENT_NOTICE,
    Sanitized,
    clean_text,
    injection_signals,
    sanitize_address,
    sanitize_address_text,
    sanitize_text,
)

# Labels that are common in mail but missing in Python or usually wrong
_CHARSET_ALIASES = {
    "us-ascii": "utf-8",  # 8-bit data labelled us-ascii is almost always utf-8
    "ascii": "utf-8",
    "gb2312": "gb18030",  # gb2312 ⊂ gbk ⊂ gb18030; mislabelled GBK is common
    "gbk": "gb18030",
    "x-gbk": "gb18030",
    "x-mac-roman": "mac_roman",
    "macintosh": "mac_roman",
    "ks_c_5601-1987": "cp949",
}

# Codecs that Python counts as text but that reinterpret the content instead of
# decoding a character encoding (unicode_escape interprets \x41, punycode/idna are
# domain name formats)
_REJECTED_CODECS = {"unicode-escape", "raw-unicode-escape", "punycode", "idna", "undefined"}
_BOM_CODECS = {"utf-16", "utf-32"}


def _lookup_charset(charset: str | None) -> str | None:
    """Return a usable codec name for a MIME charset, or None."""
    if not charset:
        return None
    name = str(charset).strip().strip('"').lower()
    name = name.split("*", 1)[0]  # RFC 2231 §5: language tag, "utf-8*sv"
    name = _CHARSET_ALIASES.get(name, name)
    try:
        info = codecs.lookup(name)
    except (LookupError, ValueError, TypeError):
        return None
    if not getattr(info, "_is_text_encoding", True) or info.name in _REJECTED_CODECS:
        return None
    return info.name


def _decode_bytes(data: bytes, charset: str | None) -> str:
    """Decode bytes with the declared charset without ever raising.

    Order: declared charset (strict) → utf-8 (strict) → cp1252 (strict) →
    declared charset with replacement characters → latin-1, which always succeeds.
    """
    codec = _lookup_charset(charset)
    if codec in _BOM_CODECS and not data.startswith(
        (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE, codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)
    ):
        codec = None  # without a BOM Python guesses the byte order and gives mojibake
    for candidate in (codec, "utf-8", "cp1252"):
        if candidate is None:
            continue
        try:
            return data.decode(candidate)
        except (UnicodeError, LookupError, ValueError):
            continue
    if codec is not None:
        try:
            return data.decode(codec, errors="replace")
        except (UnicodeError, LookupError, ValueError):
            pass
    return data.decode("latin-1")


# RFC 2047 encoded-word. encoded-text must not contain '?' (§4), so the text
# ends at the first '?' — otherwise every unterminated "=?" looks for "?=" all
# the way to the end of the header and decoding becomes quadratic (S1). An
# unencoded '?' last in a Q word ("du??=") is still allowed, as in email.header.
_ENCODED_WORD_RE = re.compile(
    r"=\?(?P<charset>[^?]*)\?(?P<encoding>[qQbB])\?(?P<text>[^?]*\??)\?="
)


def _decode_encoded_word(encoding: str, text: str) -> bytes | None:
    try:
        if encoding.lower() == "q":
            return email.quoprimime.header_decode(text).encode("latin-1")
        padded = text + "=" * (-len(text) % 4)
        return binascii.a2b_base64(padded.encode("ascii"))
    except (binascii.Error, UnicodeError, ValueError):
        return None


def _decode_rfc2047(text: str) -> str:
    """Decode RFC 2047 words. Whitespace between two encoded words is removed, and
    adjacent words with the same charset are decoded together so that a character
    split between two words becomes whole."""
    out: list[str] = []
    pending = b""
    pending_charset = ""
    prev_encoded = False
    pos = 0

    def flush() -> None:
        nonlocal pending
        if pending:
            out.append(_decode_bytes(pending, pending_charset))
        pending = b""

    for m in _ENCODED_WORD_RE.finditer(text):
        between = text[pos : m.start()]
        pos = m.end()
        decoded = _decode_encoded_word(m.group("encoding"), m.group("text"))
        if decoded is None:  # broken encoded word — keep it as text
            flush()
            out.append(between + m.group(0))
            prev_encoded = False
            continue
        charset = m.group("charset")
        if not (prev_encoded and not between.strip()):
            flush()
            out.append(between)
        elif charset.lower() != pending_charset.lower():
            flush()
        if not pending:
            pending_charset = charset
        pending += decoded
        prev_encoded = True
    flush()
    out.append(text[pos:])
    return "".join(out)


def _header_to_text(value) -> str:
    """Turn a raw header value into str without losing 8-bit characters.

    Both the compat32 parser and IMAP metadata leave raw UTF-8 (RFC 6532) as a
    surrogateescape str or as a Header object with unknown-8bit; str() on them
    gives U+FFFD. The bytes are instead decoded as utf-8 → cp1252 → latin-1.
    """
    if isinstance(value, email.header.Header):
        try:
            return "".join(
                part if isinstance(part, str)
                else _decode_bytes(part, None if charset in (None, "unknown-8bit") else charset)
                for part, charset in email.header.decode_header(value)
            )
        except Exception:
            return str(value)
    text = str(value)
    if any("\udc80" <= ch <= "\udcff" for ch in text):
        text = _decode_bytes(text.encode("utf-8", "surrogateescape"), None)
    return text


def decode_header_value(value) -> str:
    if not value:
        return ""
    value = _header_to_text(value)
    # Decoded words can hide line breaks (CR/LF but also \v, \f, \x1c-\x1e,
    # \x85, U+2028/2029, which str.splitlines() counts) — join into one line so
    # that the value cannot inject headers
    text = _decode_rfc2047(value)
    lines = text.splitlines()
    if lines == [text] or not lines:
        return text
    # Linear time (no regex with overlapping \s*, which gave ReDoS); trim
    # every line so that a folded line "a\r\n b" becomes "a b" and not "a  b"
    return " ".join(stripped for line in lines if (stripped := line.strip()))


# Characters that require quoting of the display name (RFC 5322 specials, like formataddr)
_ADDR_SPECIALS_RE = re.compile(r'[][\\()<>@,:;".]')
_ADDR_ESCAPES_RE = re.compile(r'[\\"]')
# What str.splitlines() counts as a line break
_LINE_BREAKS = frozenset("\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029")


def _strip_address_whitespace(addr: str) -> str:
    """Remove folding and whitespace from the address part, except spaces and tabs
    inside a quoted local part ("a b"@x.se), where they belong to the address (F5).
    Line breaks are always removed, so the address cannot inject headers."""
    out: list[str] = []
    quoted = escaped = False
    for ch in addr:
        if ch in _LINE_BREAKS:
            continue
        if escaped:
            escaped = False
        elif quoted and ch == "\\":
            escaped = True
        elif ch == '"':
            quoted = not quoted
        elif ch.isspace() and not quoted:
            continue
        out.append(ch)
    return "".join(out)


def parse_addresses(header_value) -> list[tuple[str, str]]:
    """Parse an address header into (name, address) pairs with decoded names.

    The address list is split BEFORE the RFC 2047 decoding, so that an encoded
    comma or "<…>" in the name cannot create new addresses. Only the name is
    decoded: encoded words are not allowed in the address part (RFC 2047 §5),
    and decoding them there would let the sender manufacture another address.
    """
    if not header_value:
        return []
    text = _header_to_text(header_value)
    pairs = []
    for name, addr in email.utils.getaddresses([text]):
        name, addr = decode_header_value(name), _strip_address_whitespace(addr)
        if addr:  # a name without an address cannot be sent to
            pairs.append((name, addr))
    return pairs


def _parses_to(formatted: str, addr: str) -> bool:
    """Does the string give exactly one address, and is it addr?"""
    try:
        found = [a for _, a in email.utils.getaddresses([formatted]) if a]
    except Exception:
        return False
    return found == [addr]


def format_address(name: str, addr: str) -> str:
    """Like email.utils.formataddr but without RFC 2047-encoding non-ASCII names:
    names with special characters are quoted so that the string can be parsed back.

    No difference in interpretation: the result always parses to exactly addr
    (which reply_to_email sends to). If that is not possible with the name, it
    becomes just the address, and if not even that can be parsed back it becomes "".
    """
    candidates = [addr]
    if name:
        if _ADDR_SPECIALS_RE.search(name):
            name = '"%s"' % _ADDR_ESCAPES_RE.sub(r"\\\g<0>", name)
        candidates.insert(0, f"{name} <{addr}>")
    for candidate in candidates:
        if addr and _parses_to(candidate, addr):
            return candidate
    return ""


def _format_shown(name: str, raw: str, shown: str) -> str:
    """format_address for the raw address, with the address part shown as shown
    (the raw address with invisible characters as [U+XXXX], see sanitize_address)."""
    formatted = format_address(name, raw)
    if shown == raw or not formatted:
        return formatted
    if formatted == raw:
        return shown
    return formatted[: -len(raw) - 2] + f"<{shown}>"


def extract_addresses(header_value: str | None) -> list[str]:
    formatted = (format_address(name, addr) for name, addr in parse_addresses(header_value))
    return [a for a in formatted if a]


def _safe_decode(payload: bytes, charset: str | None) -> str:
    """Decode the payload with the given charset without raising (see _decode_bytes)."""
    return _decode_bytes(payload, charset)


_MAX_MIME_DEPTH = 100


def _filename(part: Message) -> str:
    """Bilagans filnamn, avkodat men orensat (se _clean_filename)."""
    try:
        return decode_header_value(part.get_filename())
    except Exception:
        return ""


def _clean_filename(filename: str) -> Sanitized:
    """The file name is controlled by the sender: invisible characters and bidi
    controls (faktura<RLO>fdp.exe, shown as "fakturaexe.pdf") are removed."""
    return sanitize_text(filename)


def _disposition(part: Message) -> str | None:
    try:
        return part.get_content_disposition()  # gemener: "attachment"/"inline"
    except Exception:
        return None


def _attachment_bytes(part: Message) -> bytes:
    """The attachment's content. An attached email (message/rfc822) becomes the whole email."""
    if part.is_multipart():
        # message/rfc822: get_payload(decode=True) is None for multipart
        try:
            return b"".join(p.as_bytes() for p in part.get_payload() if isinstance(p, Message))
        except Exception:
            return b""
    return part.get_payload(decode=True) or b""


def _attachment(part: Message, filename: str) -> dict[str, Any]:
    size = len(_attachment_bytes(part))
    return {"filename": filename, "content_type": part.get_content_type(), "size": size}


def _text_of(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not payload:
        return ""
    try:
        charset = part.get_content_charset()
    except Exception:
        charset = None
    return _safe_decode(payload, charset)


def _collect(part: Message, out: dict[str, list], depth: int = 0, section: str = "") -> None:
    """Collect the body text and attachments of a message.

    Does not descend into message/* (forwarded emails are attachments, not part
    of the outer email). In multipart/alternative one variant per type is taken;
    in other multiparts (mixed, related, signed …) all inline text parts are joined.

    Attachments are collected as (part, file name, part number), where the part
    number is IMAP's section number (RFC 3501 §6.4.5, e.g. "1.2") — stable for the email.
    """
    if depth > _MAX_MIME_DEPTH:
        return
    ctype = part.get_content_type()
    maintype = part.get_content_maintype()
    here = section or "1"  # a message without multipart only has part 1

    if maintype == "message" and part.is_multipart():
        out["attachments"].append((part, _filename(part), here))
        return

    if part.is_multipart():
        children = [c for c in part.get_payload() if isinstance(c, Message)]
        numbered = [
            (child, f"{section}.{n}" if section else str(n))
            for n, child in enumerate(children, 1)
        ]
        if part.get_content_subtype() != "alternative":
            for child, child_section in numbered:
                _collect(child, out, depth + 1, child_section)
            return
        for child, child_section in numbered:
            sub: dict[str, list] = {"plain": [], "html": [], "attachments": []}
            _collect(child, sub, depth + 1, child_section)
            for kind in ("plain", "html"):
                if not out[kind] and any(sub[kind]):
                    out[kind].extend(sub[kind])
            out["attachments"].extend(sub["attachments"])
        return

    disposition = _disposition(part)
    filename = _filename(part)
    is_text_body = (
        ctype in ("text/plain", "text/html") or maintype == "multipart"  # broken multipart without boundary
    ) and disposition != "attachment" and (not filename or disposition == "inline")
    if is_text_body:
        if text := _text_of(part):
            out["html" if ctype == "text/html" else "plain"].append(text)
    elif disposition == "attachment" or filename:
        out["attachments"].append((part, filename, here))
    elif disposition == "inline" or part.get("Content-ID"):
        pass  # embedded resource without a file name, e.g. a cid logo in multipart/related
    elif maintype == "text" and ctype != "text/calendar":
        pass  # annan textvariant i alternative, t.ex. text/x-amp-html
    else:
        out["attachments"].append((part, filename, here))


def _parts(msg: Message) -> dict[str, list]:
    """Body parts and attachments. out["filename_removed"] is the number of
    characters cleaned from the attachments' file names (an integer in a list)."""
    out: dict[str, list] = {"plain": [], "html": [], "attachments": []}
    _collect(msg, out)
    attachments = []
    removed = 0
    for index, (part, filename, section) in enumerate(out["attachments"]):
        cleaned = _clean_filename(filename)
        removed += cleaned.count
        attachments.append({"index": index, "part": section, **_attachment(part, cleaned.text)})
    out["attachments"] = attachments
    out["filename_removed"] = [removed]
    return out


def get_attachment_part(raw: bytes, index: int) -> dict[str, Any]:
    """Extract attachment number ``index`` (0-based) from a raw email.

    The same MIME walk as the attachment list in parse_email, so the index points
    to exactly the attachment listed there. Returns index, part, filename,
    content_type, size, charset (or None) and data (the attachment's bytes).
    """
    msg = email.message_from_bytes(raw)
    out: dict[str, list] = {"plain": [], "html": [], "attachments": []}
    _collect(msg, out)
    found = out["attachments"]
    if not 0 <= index < len(found):
        if not found:
            raise ValueError(i18n.t('Mejlet har inga bilagor'))
        count = f"{len(found)} bilaga" if len(found) == 1 else f"{len(found)} bilagor"
        raise ValueError(
            i18n.t(
                'Ingen bilaga med index {index} — mejlet har {count} (index 0–{v})',
                index=index,
                count=count,
                v=len(found) - 1,
            )
        )
    part, filename, section = found[index]
    data = _attachment_bytes(part)
    try:
        charset = part.get_content_charset()
    except Exception:
        charset = None
    return {
        "index": index,
        "part": section,
        "filename": _clean_filename(filename).text,
        "content_type": part.get_content_type(),
        "size": len(data),
        "charset": charset,
        "data": data,
    }


def get_body(msg: Message) -> dict[str, str]:
    parts = _parts(msg)
    return {"plain": "\n".join(parts["plain"]), "html": "\n".join(parts["html"])}


def get_attachments(msg: Message) -> list[dict[str, Any]]:
    return _parts(msg)["attachments"]


def _strip_html(html: str) -> str:
    """Turn HTML into readable text (see html_text.html_to_text)."""
    return html_to_text(html)


def _strip_quotes_and_signature(text: str) -> str:
    """Remove quotes (lines starting with >) and signature blocks (after '-- ')."""
    lines = text.splitlines()
    result = []
    for line in lines:
        # The signature delimiter is exactly "-- " (RFC 3676 §4.3); a lone "--"
        # is often a separator in the middle of the text and must not cut the rest
        if line == "-- ":
            break
        # Skip quoted lines
        if line.startswith(">"):
            continue
        result.append(line)
    return "\n".join(result)


def _truncate(text: str, max_length: int | None) -> str:
    """Truncate text to max_length characters with a hint about what remains."""
    if max_length is None or len(text) <= max_length:
        return text
    remaining = len(text) - max_length
    return text[:max_length] + f"\n[...{remaining} characters remaining]"


_BODY_FORMATS = ("text", "full", "stripped")

# The established spelling for headers that callers look up in the headers dict
_CANONICAL_HEADERS = {
    name.lower(): name
    for name in (
        "From", "To", "Cc", "Bcc", "Reply-To", "Sender", "Subject", "Date",
        "Message-ID", "In-Reply-To", "References", "Return-Path", "Received",
        "MIME-Version", "Content-Type", "Content-Transfer-Encoding",
        "Content-Disposition", "Content-ID", "List-Unsubscribe", "List-Id",
    )
}


# Headers with addresses: only the display names are cleaned (sanitize_address_text)
_ADDRESS_HEADERS = frozenset(
    {"from", "to", "cc", "bcc", "reply-to", "sender", "return-path", "delivered-to",
     "resent-from", "resent-to", "resent-cc", "resent-bcc", "resent-sender"}
)
# Identifiers that other tools look up with (threads, replies): only shown
# as ASCII <msg-id>s (see clean_msg_ids)
_IDENTIFIER_HEADERS = frozenset({"message-id", "in-reply-to", "references", "resent-message-id"})
# msg-id: "<" … ">" without whitespace; ASCII and at most the length of a header line
_MSG_ID_TOKEN_RE = re.compile(r"<[^<>\s]+>")
_MAX_MSG_ID_LEN = 998
_MSG_ID_UNSAFE_RE = re.compile(r"[\x00-\x1f\x7f]")


def clean_msg_ids(value) -> Sanitized:
    """Message-ID, In-Reply-To, References: only the ASCII <msg-id>s in the
    header, separated by one space.

    RFC 2047 words are never decoded (encoded words are not allowed in msg-id,
    RFC 2047 §5) — an encoded word stays as visible ASCII. Ids with 8-bit
    characters, control characters or an unreasonable length, and all text
    between ids, are left out. removed counts the invisible characters the
    header would have shown decoded (tag characters in an encoded word or in
    raw UTF-8), so that they are flagged in suspicious_content. Linear time.
    """
    if not value:
        return Sanitized("")
    text = _header_to_text(value)
    ids = [
        msg_id for msg_id in _MSG_ID_TOKEN_RE.findall(text)
        if msg_id.isascii() and len(msg_id) <= _MAX_MSG_ID_LEN and not _MSG_ID_UNSAFE_RE.search(msg_id)
    ]
    return Sanitized(" ".join(ids), sanitize_text(decode_header_value(value)).removed)


def _clean_header(lower: str, value: str) -> Sanitized:
    """Clean a decoded header value according to the kind of header it is.
    Identifiers are taken care of by _headers_dict (before decoding)."""
    if lower in _ADDRESS_HEADERS:
        return sanitize_address_text(value)
    return sanitize_text(value)


def _headers_dict(msg: Message, counts: dict[str, int] | None = None) -> dict[str, str]:
    """Headers as str. Keys are case-insensitive in email (RFC 5322):
    well-known headers get the established spelling, others the spelling of the
    first occurrence, and for duplicates the first occurrence applies — the same
    value that message_id/references and others build on.

    The values are cleaned of invisible characters (see _clean_header); the
    number of removed characters is put in counts["headers"]."""
    headers: dict[str, str] = {}
    seen: set[str] = set()
    removed = 0
    for key, value in msg.raw_items():
        lower = key.lower()
        if lower in seen:
            continue
        seen.add(lower)
        if lower in _IDENTIFIER_HEADERS:
            cleaned = clean_msg_ids(value)
        else:
            cleaned = _clean_header(lower, decode_header_value(value))
        removed += cleaned.count
        headers[_CANONICAL_HEADERS.get(lower, key)] = cleaned.text
    if counts is not None and removed:
        counts["headers"] = counts.get("headers", 0) + removed
    return headers


def _hidden_total(result: Sanitized) -> int:
    return result.count + result.kept_in_address


def clean_raw_headers(headers: dict[str, str]) -> "tuple[dict[str, str], FieldCleaner]":
    """Clean RAW header values (get_email_headers) without decoding them needlessly.

    - Message-ID, In-Reply-To, References: only ASCII <msg-id>s (clean_msg_ids).
    - Address headers: display names are cleaned, invisible characters in the
      address are shown as [U+XXXX] (sanitize_address_text); other headers are
      cleaned as text.
    - RFC 2047 words are left encoded, EXCEPT when the decoded value would
      contain invisible characters: then the decoded and cleaned value is shown,
      so that no hidden characters can be tucked into an encoded word that the
      client decodes.

    Returns (values, FieldCleaner) where the cleaner counts per header name.
    """
    clean = FieldCleaner()
    values: dict[str, str] = {}
    for name, raw in headers.items():
        lower = name.lower()
        if lower in _IDENTIFIER_HEADERS:
            values[name] = clean.add(name, clean_msg_ids(raw))
            continue
        cleaner = sanitize_address_text if lower in _ADDRESS_HEADERS else sanitize_text
        as_raw = cleaner(raw)
        if "=?" in raw:
            decoded = cleaner(decode_header_value(raw))
            if _hidden_total(decoded) > _hidden_total(as_raw):
                as_raw = decoded
        values[name] = clean.add(name, as_raw).strip()
    return values, clean


def _raw_header(msg: Message, name: str) -> str | None:
    """The first occurrence of a header, raw (before compat32's Header conversion)."""
    wanted = name.lower()
    for key, value in msg.raw_items():
        if key.lower() == wanted:
            return value
    return None


class FieldCleaner:
    """Cleans sender-controlled fields and counts removed characters per field."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.categories: dict[str, int] = {}
        self.kept_in_address = 0

    def add(self, key: str, result: Sanitized) -> str:
        if result.count:
            self.counts[key] = self.counts.get(key, 0) + result.count
            for category, n in result.removed.items():
                self.categories[category] = self.categories.get(category, 0) + n
        self.kept_in_address += result.kept_in_address
        return result.text

    def text(self, key: str, value: str) -> str:
        return self.add(key, sanitize_text(value))

    def address_text(self, key: str, value: str) -> str:
        return self.add(key, sanitize_address_text(value))

    def pair(self, key: str, name: str, addr: str) -> tuple[str, str]:
        return self.text(key, name), self.add(key, sanitize_address(addr))


def suspicious_reasons(
    texts: list[str], clean: FieldCleaner, html_report: HtmlText | None = None
) -> list[str]:
    """Reasons why the email looks like it contains prompt injection.

    texts is already cleaned text (subject, body …), clean what was cleaned in
    the email's fields. Fixed texts and counts — none of the sender's text
    follows along. The email is not blocked; the list is a warning to the client.
    Used by get_email and for every row in the listings.
    """
    if html_report is None:
        html_report = HtmlText("")
    reasons: list[str] = []
    visible = injection_signals("\n".join(texts + [html_report.text, html_report.white_text]))
    reasons += [f"misstänkt instruktion till modellen: {label}" for label in visible]
    hidden = injection_signals(html_report.hidden_text)
    reasons += [
        f"misstänkt instruktion till modellen i gömd HTML-text: {label}"
        for label in hidden if label not in visible
    ]
    if html_report.unsafe:
        reasons.append(
            "HTML:en kunde inte tolkas säkert: det som inte gick att tolka är utelämnat ur texten"
        )
    # Hidden and white HTML text is not flagged by itself: in a measurement on 300
    # real emails, 228 had hidden elements (preheader text, mobile versions) and 30
    # white text, without any injection pattern. It is counted in hidden_html instead.
    if n := clean.categories.get("tag"):
        reasons.append(f"osynliga Unicode-taggtecken borttagna: {n} (kan bära dolda instruktioner)")
    if n := clean.categories.get("bidi"):
        reasons.append(f"bidi-styrtecken borttagna: {n} (kan vända visningsordningen för läsaren)")
    if clean.kept_in_address:
        reasons.append(
            f"osynliga tecken i en adress: {clean.kept_in_address} (visas som [U+XXXX]; "
            "svara inte till adressen)"
        )
    return reasons


# Longer than this is not a date (an RFC 5322 date-time is under 40 characters,
# with a comment such as "(CEST)" somewhat more); longer text is not parsed at all
_MAX_DATE_LEN = 200


# The year in the common form "[Tue, ]14 Oct 26 …" or "14-Oct-26": two or three digits
_DATE_YEAR_RE = re.compile(r"^(\s*(?:[A-Za-z]+,?\s*)?\d{1,2}[\s-]+[A-Za-z]+[\s-]+)(\d{2,3})(?=\s)")
# A leap second (23:59:60), which datetime cannot represent
_LEAP_SECOND_RE = re.compile(r"(\d{1,2}:\d{2}):60(?!\d)")
# A zone with only hours ("+02") or with a colon ("+02:00"), last or before a comment
_SHORT_ZONE_RE = re.compile(r"(\s[+-]\d{2})(?::(\d{2}))?(\s*(?:\([^()]*\))?\s*)$")
_UTC_UNKNOWN_LOCAL_RE = re.compile(r"\s-0000(?:\s*\([^()]*\))?\s*$")


def _two_digit_year(m: re.Match[str]) -> str:
    year = int(m.group(2))
    if len(m.group(2)) == 2:
        year += 2000 if year < 50 else 1900  # RFC 5322 §4.3
    else:
        year += 1900  # three-digit year: year − 1900 (RFC 5322 §4.3)
    return f"{m.group(1)}{year}"


def iso_date(value: str | None) -> str | None:
    """An RFC 5322 date as ISO 8601 with time zone ("2026-10-14T21:45:52+02:00").

    The sender's own time zone is kept. -0000 is UTC (RFC 5322 §3.3). If the zone
    is missing, or is an unknown letter zone (e.g. CEST, which RFC 5322 §4.3 says
    is to be treated as unknown), it becomes local time WITHOUT an offset
    ("2026-10-14T21:45:52") instead of a made-up zone. Two-digit years 00–49
    become 20xx and 50–99 19xx, three-digit years + 1900 (RFC 5322 §4.3).
    "+02" and "+02:00" are read as +0200, and a leap second (23:59:60) as
    23:59:59. None if the date cannot be parsed.
    """
    if not value or len(value) > _MAX_DATE_LEN:
        return None
    try:
        text = _DATE_YEAR_RE.sub(_two_digit_year, value.strip(), count=1)
        text = _LEAP_SECOND_RE.sub(r"\1:59", text, count=1)
        text = _SHORT_ZONE_RE.sub(lambda m: f"{m.group(1)}{m.group(2) or '00'}{m.group(3)}", text, count=1)
        when = email.utils.parsedate_to_datetime(text)
        if when.tzinfo is None and _UTC_UNKNOWN_LOCAL_RE.search(text):
            when = when.replace(tzinfo=timezone.utc)
        return when.isoformat()
    except Exception:  # ValueError, TypeError, IndexError, OverflowError …
        return None


def _hidden_html(report: HtmlText) -> dict[str, Any]:
    """Hidden content in the HTML part (counts, never text). An empty dict if none."""
    out: dict[str, Any] = {}
    if report.hidden_elements:
        out["elements"] = report.hidden_elements
        out["reasons"] = dict(sorted(report.hidden_reasons.items()))
        out["hidden_chars"] = len(report.hidden_text)
    if report.white_text:
        out["white_text_chars"] = len(report.white_text)
    return out


def parse_email(
    raw: bytes,
    body_format: str = "text",
    max_length: int | None = 500,
) -> dict[str, Any]:
    if body_format not in _BODY_FORMATS:
        raise ValueError(
            i18n.t(
                'Okänt body_format {body_format!r} — giltiga värden: {join}',
                body_format=body_format,
                join=', '.join(_BODY_FORMATS),
            )
        )
    if max_length is not None and max_length < 0:
        raise ValueError(i18n.t(
                'max_length måste vara 0 eller större (eller None), fick {max_length}',
                max_length=max_length,
            ))
    msg = email.message_from_bytes(raw)
    parts = _parts(msg)
    clean = FieldCleaner()
    if parts["filename_removed"][0]:
        clean.counts["attachments"] = parts["filename_removed"][0]

    # The whole text is cleaned before formatting and truncation. The HTML text
    # is cleaned after html_to_text, since entities (&#8203; &zwnj;) can decode
    # to invisible characters.
    body_plain = clean.text("body_plain", "\n".join(parts["plain"]))
    body_html = clean.text("body_html", "\n".join(parts["html"]))
    # The HTML text (without hidden elements) is needed even when there is a text
    # part: the injection warning looks at both visible and hidden HTML text
    html_report = html_to_text_report(body_html) if body_html else HtmlText("")
    full_plain = body_plain

    if body_format == "full":
        # Return the raw bodies without truncation
        pass
    elif body_format == "text":
        # If the text is missing (or only whitespace, common in mailings): use HTML
        if not body_plain.strip() and body_html:
            body_plain = clean.text("body_plain", html_report.text)
        body_plain = _truncate(body_plain, max_length)
    elif body_format == "stripped":
        if not body_plain.strip() and body_html:
            body_plain = clean.text("body_plain", html_report.text)
        body_plain = _strip_quotes_and_signature(body_plain)
        body_plain = _truncate(body_plain, max_length)

    has_html = bool(body_html)
    html_reasons: list[str] = []
    if body_format == "full":
        # Raw HTML is included; hidden content in it is flagged, since it reaches
        # the model here (but not in body_plain)
        if html_report.hidden_elements:
            html_reasons.append(
                f"gömd HTML-text i body_html: {html_report.hidden_elements} element "
                "(syns inte för läsaren men finns i den råa HTML:en)"
            )
        if n := sanitize_text(html.unescape(body_html)).removed.get("tag"):
            html_reasons.append(
                f"osynliga Unicode-taggtecken som HTML-entiteter i body_html: {n} "
                "(kan bära dolda instruktioner)"
            )
    else:
        # In "text" and "stripped" no HTML is returned: its visible text is
        # already in body_plain (when the text part is missing), and it is in raw
        # HTML that hidden text lives. Raw HTML is given by body_format="full".
        body_html = None

    # The display names are cleaned. Nothing is removed from the addresses:
    # invisible characters are shown as [U+XXXX] and flagged, so that the display
    # reveals exactly what the header says (and sending refuses such addresses)
    addresses = {
        key: [clean.pair(key, n, a) for n, a in parse_addresses(_raw_header(msg, name))]
        for key, name in (
            ("from", "From"), ("to", "To"), ("cc", "Cc"), ("bcc", "Bcc"), ("reply_to", "Reply-To")
        )
    }
    raw_addresses = {
        key: [a for _, a in parse_addresses(_raw_header(msg, name))]
        for key, name in (
            ("from", "From"), ("to", "To"), ("cc", "Cc"), ("bcc", "Bcc"), ("reply_to", "Reply-To")
        )
    }
    formatted = {
        key: [
            f for f in (_format_shown(n, raw, shown) for (n, shown), raw in zip(pairs, raw_addresses[key]))
            if f
        ]
        for key, pairs in addresses.items()
    }
    # Without a parseable address (only a name, broken header): show the decoded text
    from_ = ", ".join(formatted["from"])
    if not any("@" in addr for _, addr in addresses["from"]):
        # Only a name: show the decoded text — but never if the decoded text
        # itself can be parsed as addresses (encoded "a@x.se, evil@y.se")
        decoded = decode_header_value(_raw_header(msg, "From"))
        if not any("@" in a for _, a in email.utils.getaddresses([decoded])):
            # No address to reply to: everything is cleaned as text, also words with @
            from_ = clean.text("from", decoded)

    subject = clean.text("subject", decode_header_value(_raw_header(msg, "Subject")))
    result = {
        "message_id": clean.add("message_id", clean_msg_ids(_raw_header(msg, "Message-ID"))),
        "subject": subject,
        "from": from_,
        "to": formatted["to"],
        "cc": formatted["cc"],
        "bcc": formatted["bcc"],
        "reply_to": formatted["reply_to"],
        # (name, address) pairs, for callers that want the address without parsing again
        "addresses": {key: [[n, a] for n, a in pairs] for key, pairs in addresses.items()},
        "date": (date := clean_text(decode_header_value(_raw_header(msg, "Date")))),
        "date_iso": iso_date(date),
        "body_plain": body_plain,
        "body_html": body_html,
        "has_html": has_html,
        "attachments": parts["attachments"],
        "in_reply_to": clean.add("in_reply_to", clean_msg_ids(_raw_header(msg, "In-Reply-To"))),
        "references": clean.add("references", clean_msg_ids(_raw_header(msg, "References"))),
        "headers": _headers_dict(msg, clean.counts),
    }
    # Marking for the client: the content above is the sender's, and what was
    # cleaned away (number of characters per field, only fields where something was removed)
    result["untrusted_content_notice"] = UNTRUSTED_CONTENT_NOTICE
    result["sanitized"] = dict(clean.counts)
    result["suspicious_content"] = (
        suspicious_reasons(
            # Display names and attachment names are also controlled by the sender
            [subject, full_plain]
            + [name for pairs in addresses.values() for name, _ in pairs if name]
            + [from_]
            + [a["filename"] for a in parts["attachments"] if a.get("filename")],
            clean,
            html_report,
        )
        + html_reasons
    )
    # Hidden HTML elements (still in body_html but not in body_plain) and
    # white text without a background colour, as counts
    result["hidden_html"] = _hidden_html(html_report)
    return result


def parse_envelope(envelope_data: str) -> dict[str, str]:
    """Parse an IMAP ENVELOPE string into a simple dict with metadata."""
    # Returns raw data — full parsing is done by aioimaplib
    return {"raw": envelope_data}
