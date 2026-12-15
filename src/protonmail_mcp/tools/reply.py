import email
import email.policy
import html
import logging
import re
from collections.abc import Sequence
from email.headerregistry import Address
from email.message import EmailMessage, Message
from email.utils import parseaddr, parsedate_to_datetime

from .. import i18n
from .._sdk import Context

from .. import imap_labels
from ..attachments import load_for_sending
from ..email_parser import parse_addresses
from ..imap_bulk import BEST_EFFORT_ERRORS
from . import _get_app, SENDS, tool
from ._types import AttachmentArg, Mailbox, OptionalStr
from ._uids import Uid
from .messages import _not_found

logger = logging.getLogger(__name__)

# Reply and forward prefixes in different languages: Re, SV (sv, da, no),
# AW (de), VS (fi), Antw (nl), Fw/Fwd, VB (sv "vidarebefordrat"), with an optional
# counter such as "Re[2]:" or "RE (3):". The pattern is matched from a given
# position and has no adjacent \s* — the subject is controlled by the sender, and
# overlapping quantifiers gave quadratic time on long runs of whitespace.
_PREFIX_RE = re.compile(
    r"(?:re|sv|aw|vs|antw|fwd?|vb)(?:[ \t]*(?:\[\d+\]|\(\d+\)))?[ \t]*:",
    re.IGNORECASE,
)
_WS_RE = re.compile(r"\s*")

_MSGID_RE = re.compile(r"<[^<>\s]+>")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# A msg-id longer than this would give header lines over 998 characters
_MAX_MSGID_CHARS = 500
# [^<>]* instead of [^>]*: otherwise the search becomes quadratic on "<body<body…"
_BODY_OPEN_RE = re.compile(r"<body\b[^<>]*>", re.IGNORECASE)
_CID_REF_RE = re.compile(r"cid:([^\s\"'<>()]+)", re.IGNORECASE)
# A tag starts with a letter, / ! or ? ("1 < 2" is text). [^<>]* makes every
# attempt stop at the next "<", so the scan becomes linear.
_TAG_RE = re.compile(r"<[/!?a-zA-Z][^<>]*>")
_TAG_NAME_RE = re.compile(r"</?([a-zA-Z0-9]+)")
_BLOCK_TAGS = frozenset(
    "br p div tr li h1 h2 h3 h4 h5 h6 table ul ol blockquote title hr".split()
)

# How large a header in the original may be before it is parsed. The header
# parser in email.policy is superlinear (a 1 MB subject took over 20 s), and the
# original is controlled by the sender. Normal headers are far below a kilobyte.
_MAX_HEADER_CHARS = 50_000

# References is trimmed as in ordinary email programs: the thread's root and the latest
_MAX_REFERENCES = 50


# MIME headers parsed for every part (type, disposition, encoding) are normally
# under a couple of hundred characters; the sum of all headers in all parts is
# limited too, since every part has headers of its own that the sender controls.
_MAX_MIME_HEADER_CHARS = 2_000
_MAX_TOTAL_HEADER_CHARS = 1_000_000
# The parsing is roughly quadratic in the header length (a Content-Type of
# 10,000 characters with comments: 0.16 s, and every part is read several times),
# and the headers of attached parts are also refolded by the generator on sending.
# Hence a budget for the sum of length² over MIME headers in all parts and all
# headers in subparts. Ordinary emails are several orders of magnitude below.
_MAX_HEADER_COST = 50_000_000
# Deeper nesting gives RecursionError in the email package (about 990 levels)
_MAX_MIME_DEPTH = 50
# Every part is parsed (Content-Type) with email.policy: 20,000 small parts took
# several seconds. Ordinary emails have at most a few dozen parts.
_MAX_MIME_PARTS = 1_000
_MIME_HEADERS = frozenset(
    ("content-type", "content-disposition", "content-transfer-encoding")
)


def _parse_original(raw: bytes) -> EmailMessage:
    """Parse the original with the modern policy.

    Headers are then read case-insensitively and decoded correctly, also raw
    UTF-8 headers (RFC 6532) and RFC 2047-encoded names.
    """
    # The size check is done on a compat32 parse, which is cheap: the parse with
    # email.policy.default itself already reads every part's Content-Type with the
    # superlinear header parser (60 parts of 45,000 characters: 0.7–1.2 s).
    try:
        _check_header_sizes(email.message_from_bytes(raw, policy=email.policy.compat32))
        return email.message_from_bytes(raw, policy=email.policy.default)
    except RecursionError:  # the parser is recursive for nested multiparts
        raise ValueError(i18n.t('Originalet är orimligt djupt nästlat')) from None


def _check_header_sizes(msg: Message) -> None:
    """Reject unreasonably large headers before any of them is parsed (linear time)."""
    total = 0
    cost = 0
    parts = 0
    stack = [(msg, 0)]
    while stack:
        part, depth = stack.pop()
        parts += 1
        if parts > _MAX_MIME_PARTS:
            raise ValueError(
                i18n.t(
                    'Originalet har orimligt många MIME-delar (över {MAX_MIME_PARTS})',
                    MAX_MIME_PARTS=_MAX_MIME_PARTS,
                )
            )
        if depth > _MAX_MIME_DEPTH:
            raise ValueError(
                i18n.t(
                    'Originalet är orimligt djupt nästlat (över {MAX_MIME_DEPTH} nivåer)',
                    MAX_MIME_DEPTH=_MAX_MIME_DEPTH,
                )
            )
        for name, value in part.raw_items():
            size = len(str(value))
            total += size
            is_mime = name.lower() in _MIME_HEADERS
            if is_mime and size > _MAX_MIME_HEADER_CHARS:
                raise ValueError(
                    i18n.t(
                        'Originalet har en orimligt stor {name}-header ({size} tecken)',
                        name=name,
                        size=size,
                    )
                )
            if is_mime or depth > 0:
                cost += size * size
        if total > _MAX_TOTAL_HEADER_CHARS or cost > _MAX_HEADER_COST:
            raise ValueError(
                i18n.t(
                    'Originalets headers är orimligt stora ({total} tecken totalt)',
                    total=total,
                )
            )
        # get_payload() instead of iter_parts(): the latter parses Content-Type
        payload = part.get_payload() if part.is_multipart() else None
        if isinstance(payload, list):
            stack.extend((sub, depth + 1) for sub in payload)


def _decode_8bit(value: str) -> str:
    """Turn raw 8-bit headers (RFC 6532) into text before parsing.

    The parser leaves them as surrogate escapes, and in address headers they
    then end up undecoded in the display name.
    """
    if value.isascii():
        return value
    data = value.encode("utf-8", "surrogateescape")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _raw_values(msg: EmailMessage, name: str, limit: int | None = _MAX_HEADER_CHARS) -> list[str]:
    """Raw (unparsed) values of a header, case-insensitively.

    The limit applies to the sum of all occurrences — otherwise the sender could
    split a huge header over many lines with the same name.
    """
    key = name.lower()
    values = [str(v) for k, v in msg.raw_items() if k.lower() == key]
    total = sum(len(v) for v in values)
    if limit is not None and total > limit:
        raise ValueError(
            i18n.t(
                'Originalets {name}-header är orimligt stor ({total} tecken)',
                name=name,
                total=total,
            )
        )
    return [_decode_8bit(v) for v in values]


def _header_text(msg: EmailMessage, name: str) -> str:
    """The decoded header value on a single line (empty if it is missing)."""
    values = _raw_values(msg, name)
    if not values:
        return ""
    try:
        value = msg.policy.header_fetch_parse(name, values[0])
    except Exception:  # broken headers must not stop a reply
        value = values[0]
    return _clean_text(str(value))


def _clean_text(text: str) -> str:
    """One line without control characters: encoded words can contain line
    breaks, NUL and the like, which must not follow into the reply's headers."""
    return " ".join(_CONTROL_RE.sub("", text).split())


def _msg_ids(msg: EmailMessage, name: str) -> list[str]:
    """Every <msg-id> in a header, in order and without junk between them.

    Read from the raw value: msg-ids are never encoded, and the regex is linear
    even for a very long References header.
    """
    ids: list[str] = []
    for value in _raw_values(msg, name, limit=None):
        # A msg-id is ASCII; an id with 8-bit characters cannot be passed on in a
        # header and is skipped, as are unreasonably long ids
        ids.extend(
            i for i in _MSGID_RE.findall(value)
            if i.isascii() and len(i) <= _MAX_MSGID_CHARS
        )
    return ids


def _threading_headers(msg: EmailMessage) -> dict[str, str]:
    """In-Reply-To and References for a reply (RFC 5322 3.6.4)."""
    own_id = next(iter(_msg_ids(msg, "Message-ID")), "")
    if not own_id:
        return {}
    # The parent chain: References, otherwise In-Reply-To if it is a single id
    parents = _msg_ids(msg, "References")
    if not parents:
        in_reply_to = _msg_ids(msg, "In-Reply-To")
        if len(in_reply_to) == 1:
            parents = in_reply_to
    chain = list(dict.fromkeys(parents + [own_id]))
    if len(chain) > _MAX_REFERENCES:
        chain = chain[:1] + chain[-(_MAX_REFERENCES - 1):]
    return {"In-Reply-To": own_id, "References": " ".join(chain)}


def _base_subject(subject: str) -> str:
    """Remove all leading reply/forward prefixes (linear time)."""
    pos = 0
    while True:
        pos = _WS_RE.match(subject, pos).end()
        match = _PREFIX_RE.match(subject, pos)
        if match is None:
            return subject[pos:]
        pos = match.end()


def _addresses(msg: EmailMessage, name: str) -> list[tuple[str, str]]:
    """(name, address) for every address in an address header.

    Read from the raw header so that name and address are kept apart: a decoded
    name such as "Svensson, Åsa" must never be passed on as an address string,
    where the comma would make it two (invalid) addresses.

    Parsed with email_parser.parse_addresses, the same parsing get_email shows:
    the list is split before the RFC 2047 decoding, quotes and comments are
    respected (an "<address>" in a comment does not become a recipient), and it
    is linear unlike the address parser in email.policy.
    """
    pairs: list[tuple[str, str]] = []
    for raw in _raw_values(msg, name):
        pairs.extend(
            (_clean_text(display), addr)
            for display, addr in parse_addresses(raw)
            if "@" in addr
        )
    return pairs


# Longer display names are dropped and only the address is kept: the address
# parser in email.policy, which SMTPClient runs on every recipient, is
# superlinear in the number of words, and a sender can make the name out of
# thousands of comments ("a@x.se (a)(a)…" gives the name "a a …").
_MAX_DISPLAY_NAME_CHARS = 256


def _format_address(display: str, addr: str) -> str:
    """An address string with the name quoted when needed ("Doe, John" <j@x.com>).

    A display name over _MAX_DISPLAY_NAME_CHARS characters is dropped and the
    bare address is returned (fail-closed: less, never a slow parse).
    """
    if len(display) > _MAX_DISPLAY_NAME_CHARS:
        return addr
    try:
        return str(Address(display_name=display, addr_spec=addr))
    except Exception:  # the address cannot be expressed with the name — send it bare
        return addr


def _own_address(app) -> str:
    """The account's own address in lower case ("" if it cannot be decided)."""
    addr = getattr(app.smtp, "account_address", "")
    return addr.lower() if isinstance(addr, str) else ""


def _from_own(msg: EmailMessage, own: str) -> bool:
    """Whether every address in From is the account itself (says nothing about who sent it)."""
    senders = _addresses(msg, "From")
    return bool(own and senders and all(addr.lower() == own for _, addr in senders))


# Bridge sets X-Pm-Origin on every email: "internal" for emails sent within
# Proton (live: all your own emails in Sent), "external" for emails from outside
_ORIGIN_HEADER = "X-Pm-Origin"
_SENT = "Sent"


async def _sent_by_me(app, msg: EmailMessage) -> bool:
    """Whether the original was demonstrably sent from the account, not just has it in From.

    From is controlled by the sender: a forged email "from" the account itself to
    a lookalike address would otherwise get the reply sent to that address.
    Counts as your own when Bridge marked it X-Pm-Origin: internal (exactly one
    such header), or when the same Proton email (X-Pm-Internal-Id) is in Sent.
    If it cannot be decided: not your own (the reply goes to From/Reply-To).
    """
    origins = msg.get_all(_ORIGIN_HEADER) or []
    if len(origins) == 1 and str(origins[0]).strip().casefold() == "internal":
        return True
    internal_id = imap_labels.internal_id_of(msg.get_all("X-Pm-Internal-Id") or [])
    if internal_id is None:
        return False
    try:
        return await imap_labels.has_internal_id(app.imap, _SENT, internal_id)
    except BEST_EFFORT_ERRORS as exc:
        logger.warning("Kunde inte kontrollera om originalet finns i Sent: %s", exc)
        return False


def _reply_recipients(
    msg: EmailMessage,
    own: str,
    reply_all: bool,
    extra_cc: list[str],
    *,
    sent_by_me: bool = False,
) -> tuple[list[str], list[str]]:
    """(To, Cc) for a reply, without the account itself and without duplicates.

    sent_by_me: the original was demonstrably sent from the account (_sent_by_me).
    Only then does the reply go to the original's recipients; an email that only
    has the account itself in From is treated like any received email.
    """
    senders = _addresses(msg, "From")
    original_to = _addresses(msg, "To")
    original_cc = _addresses(msg, "Cc")

    if sent_by_me and _from_own(msg, own):
        # A reply to your own sent email: continue to the same recipients
        to_pairs = original_to
    else:
        # If Reply-To only points to the account itself, From applies instead
        reply_to = [(d, a) for d, a in _addresses(msg, "Reply-To") if a.lower() != own]
        to_pairs = reply_to or senders
        if reply_all:
            to_pairs = to_pairs + original_to
    cc_pairs = original_cc if reply_all else []
    for value in extra_cc:
        display, addr = parseaddr(value)
        # If it cannot be parsed, the string is passed on as it is, so that
        # the SMTP client's validation gives a clear error
        cc_pairs = cc_pairs + [(display, addr) if "@" in addr else ("", value)]

    seen = {own} if own else set()

    def take(pairs: list[tuple[str, str]]) -> list[str]:
        result = []
        for display, addr in pairs:
            key = addr.lower()
            if key not in seen:
                seen.add(key)
                result.append(_format_address(display, addr) if display else addr)
        return result

    to_list = take(to_pairs)
    cc_list = take(cc_pairs)
    if not to_list:
        # E.g. your own email that only had Cc: let the copy be the recipient
        to_list, cc_list = cc_list, []
    if not to_list and own and senders and all(a.lower() == own for _, a in senders):
        # An email from the account to only itself (e.g. a reminder): the reply
        # also goes to the account itself, with the name and spelling as in the
        # original. Requires the sender to be the account itself, so that a sender
        # that cannot be parsed never becomes "myself".
        display, addr = senders[0]
        to_list = [_format_address(display, addr) if display else addr]
    if not to_list:
        raise ValueError(
            i18n.t(
                'Hittar ingen mottagare att svara till: originalet har inga andra adresser än ditt '
                'eget konto',
            )
        )
    return to_list, cc_list


def _as_list(value: str | Sequence[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


def _attribution(msg: EmailMessage) -> str:
    """"Den 2026-10-12 09:30 skrev Anna Ek:" (or shorter if the date is missing)."""
    senders = _addresses(msg, "From")
    name = (senders[0][0] or senders[0][1]) if senders else "Avsändaren"
    date = _header_text(msg, "Date")
    try:
        date = parsedate_to_datetime(date).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, IndexError, OverflowError):
        pass  # unknown date format — show it as it stands
    return f"Den {date} skrev {name}:" if date else f"{name} skrev:"


def _part_text(part: EmailMessage | None) -> str:
    """The text content of a MIME part, robust against unknown character encodings."""
    if part is None:
        return ""
    try:
        return part.get_content()
    except (LookupError, UnicodeError, KeyError, AssertionError):
        payload = part.get_payload(decode=True) or b""
        return payload.decode("utf-8", errors="replace")


def _html_to_text(markup: str) -> str:
    """A simple text version of HTML in linear time.

    Tags are removed, blocks (p, div, br …) become line breaks, script and style
    are skipped and entities are decoded. Done here instead of with
    email_parser._strip_html, whose <[^>]+> is quadratic on e.g.
    "<body<body…" — and the HTML is controlled by the sender.
    """
    pieces: list[str] = []
    pos = 0
    skip = ""
    for tag in _TAG_RE.finditer(markup):
        if not skip:
            pieces.append(markup[pos:tag.start()])
        pos = tag.end()
        text = tag.group()
        named = _TAG_NAME_RE.match(text)
        name = named.group(1).lower() if named else ""
        closing = text.startswith("</")
        if skip:
            if closing and name == skip:
                skip = ""
        elif name in ("script", "style") and not closing:
            skip = name
        elif name in _BLOCK_TAGS:
            pieces.append("\n")
    if not skip:
        pieces.append(markup[pos:])
    lines = (" ".join(line.split()) for line in html.unescape("".join(pieces)).splitlines())
    return "\n".join(line for line in lines if line)


def _original_text(msg: EmailMessage) -> str:
    """The original's body as plain text (HTML emails are turned into text)."""
    text = _part_text(msg.get_body(("plain",)))
    if not text.strip():
        text = _html_to_text(_part_text(msg.get_body(("html",))))
    return text.replace("\r\n", "\n").rstrip()


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.split("\n"))


def _insert_before_body_end(document: str, fragment: str) -> str:
    """Insert the fragment before </body> if the document has one, otherwise last."""
    end = document.lower().rfind("</body>")
    if end < 0:
        return f"{document}\n{fragment}"
    return f"{document[:end]}{fragment}\n{document[end:]}"


@tool("Svara på mejl", **SENDS)
async def reply_to_email(
    ctx: Context,
    uid: Uid,
    body: str,
    mailbox: Mailbox,
    body_html: OptionalStr = None,
    reply_all: bool = False,
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
    quote_original: bool = True,
    attachments: AttachmentArg = None,
) -> bool:
    """Svara på ett e-post. Sätter In-Reply-To, References och Re:-prefix automatiskt.

    Svaret går till originalets Reply-To om den finns, annars till From. Är
    originalet ett mejl du själv skickat går svaret till dess mottagare, och
    hade det bara dig själv som mottagare går svaret till dig själv. Ett mejl
    räknas som ditt eget bara om Proton märkt det som skickat inifrån Proton
    eller om det finns i Sent — inte bara för att From är din adress.
    Originalet citeras under svaret ("Den <datum> skrev <namn>:" och "> "-rader).

    Args:
        uid: UID för e-posten att svara på
        body: Svarstexten i klartext
        mailbox: Mappen som UID:t kom från (obligatorisk). UID:n gäller per mapp:
            samma UID i en annan mapp är ett annat mejl. Använd fältet
            mailbox från svaret av list_emails, search_emails eller get_email.
        body_html: Valfri HTML-version av svarstexten
        reply_all: Svara alla — ta även med originalets To och Cc (utom ditt eget konto)
        cc: Ytterligare kopia-adress(er)
        bcc: Hemlig kopia-adress(er)
        quote_original: Citera originalet under svaret (standard: True)
        attachments: Filer att bifoga — ett filnamn eller en lista, inom bilagekatalogen
            (PROTONMAIL_ATTACHMENT_DIR). Högst 20 filer och 25 MB tillsammans.
            Originalets bilagor följer inte med i ett svar.

    Returns:
        True om svaret skickades. Vägrar servern några av mottagarna kastas
        ett fel som anger vilka — skicka då inte om till alla.

    Raises:
        ValueError: "Inget meddelande med UID … i …" när UID:t inte finns i
            mailbox (oftast ett UID från en annan mapp) — inget skickas.
    """
    files = load_for_sending(attachments)
    app = _get_app(ctx)
    fields = await build_reply(
        app, uid, mailbox, body,
        body_html=body_html, reply_all=reply_all, cc=cc, quote_original=quote_original,
    )
    if fields is None:
        raise _not_found(uid, mailbox)
    if files:
        fields["attachments"] = files
    return await app.smtp.send_email(**fields, bcc=bcc)


async def build_reply(
    app,
    uid: str,
    mailbox: str,
    body: str,
    *,
    body_html: str | None = None,
    reply_all: bool = False,
    cc: str | Sequence[str] | None = None,
    quote_original: bool = True,
) -> dict | None:
    """The fields for a reply (arguments to SMTPClient.send_email except bcc).

    Shared by reply_to_email, which sends the reply, and create_reply_draft, which
    saves it as a draft. None if the original does not exist.
    """
    raw = await app.imap.get_message(mailbox, uid)
    if raw is None:
        return None

    msg = _parse_original(raw)

    # A single "Re: " however many prefixes, in whatever languages, there are
    subject = f"Re: {_base_subject(_header_text(msg, 'Subject'))}"

    own = _own_address(app)
    sent_by_me = _from_own(msg, own) and await _sent_by_me(app, msg)
    to_list, cc_list = _reply_recipients(
        msg, own, reply_all, _as_list(cc), sent_by_me=sent_by_me
    )

    if quote_original:
        attribution = _attribution(msg)
        original_text = _original_text(msg)
        body = f"{body}\n\n{attribution}\n{_quote(original_text)}\n"
        if body_html:
            quoted_html = html.escape(original_text).replace("\n", "<br>\n")
            body_html = _insert_before_body_end(
                body_html,
                f"<div>{html.escape(attribution)}</div>\n"
                '<blockquote type="cite" style="margin:0 0 0 .8ex;'
                'border-left:1px solid #ccc;padding-left:1ex">'
                f"{quoted_html}</blockquote>",
            )

    return {
        "to": to_list,
        "subject": subject,
        "body": body,
        "body_html": body_html,
        "cc": cc_list or None,
        "additional_headers": _threading_headers(msg),
    }


def _content_id(part: EmailMessage) -> str:
    raw = next((str(v) for k, v in part.raw_items() if k.lower() == "content-id"), "")
    return raw.strip().strip("<>").strip()


def _forward_parts(
    msg: EmailMessage, body_parts: list[EmailMessage], html: str
) -> tuple[list[EmailMessage], list[EmailMessage]]:
    """(inline parts, attachments) from the original, except the body parts.

    Every leaf part is carried over unchanged; an attached email (message/rfc822)
    is carried over as a whole. Parts that the HTML version points to with cid:
    become inline parts, so that the images keep showing.
    """
    referenced = {cid.lower() for cid in _CID_REF_RE.findall(html)}
    inline: list[EmailMessage] = []
    attached: list[EmailMessage] = []
    stack = [msg]
    while stack:  # iterative — deeply nested multiparts must not give RecursionError
        part = stack.pop()
        if part.get_content_maintype() == "multipart":
            stack.extend(reversed(list(part.iter_parts())))
        elif not any(part is body for body in body_parts):
            cid = _content_id(part)
            (inline if cid and cid.lower() in referenced else attached).append(part)
    return inline, attached


def _escape_lines(text: str) -> str:
    return html.escape(text).replace("\n", "<br>\n")


@tool("Vidarebefordra mejl", **SENDS)
async def forward_email(
    ctx: Context,
    uid: Uid,
    to: str | list[str],
    mailbox: Mailbox,
    body: str = "",
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
    attachments: AttachmentArg = None,
) -> bool:
    """Vidarebefordra ett e-post med originalets text, HTML-version och bilagor.

    Sätter Fwd:-prefix. Originalet följer med inline under ett rubrikblock
    ("Forwarded message"), både som text och — om originalet har en sådan —
    som HTML. Alla bilagor, bifogade mejl och inbäddade bilder följer med.

    Args:
        uid: UID för e-posten att vidarebefordra
        to: Mottagaradress(er)
        body: Valfri text att lägga till ovanför det vidarebefordrade meddelandet
        mailbox: Mappen som UID:t kom från (obligatorisk). UID:n gäller per mapp:
            samma UID i en annan mapp är ett annat mejl. Använd fältet
            mailbox från svaret av list_emails, search_emails eller get_email.
        cc: Kopia-adress(er)
        bcc: Hemlig kopia-adress(er)
        attachments: Ytterligare filer att bifoga, utöver originalets bilagor —
            ett filnamn eller en lista, inom bilagekatalogen (PROTONMAIL_ATTACHMENT_DIR).
            Högst 20 filer och 25 MB tillsammans.

    Returns:
        True om mejlet skickades. Vägrar servern några av mottagarna kastas
        ett fel som anger vilka — skicka då inte om till alla.

    Raises:
        ValueError: "Inget meddelande med UID … i …" när UID:t inte finns i
            mailbox (oftast ett UID från en annan mapp) — inget skickas.
    """
    files = load_for_sending(attachments)
    app = _get_app(ctx)
    fields = await build_forward(app, uid, mailbox, to, body, cc=cc)
    if fields is None:
        raise _not_found(uid, mailbox)
    if files:
        fields["attachments"] = (fields["attachments"] or []) + files
    return await app.smtp.send_email(**fields, bcc=bcc)


async def build_forward(
    app,
    uid: str,
    mailbox: str,
    to: str | Sequence[str],
    body: str = "",
    *,
    cc: str | Sequence[str] | None = None,
) -> dict | None:
    """The fields for a forward (arguments to SMTPClient.send_email except bcc).

    Shared by forward_email and create_forward_draft. None if the original does not exist.
    """
    raw = await app.imap.get_message(mailbox, uid)
    if raw is None:
        return None

    msg = _parse_original(raw)
    subject = f"Fwd: {_base_subject(_header_text(msg, 'Subject'))}"

    header_lines = ["---------- Forwarded message ----------"]
    for name in ("From", "Date", "Subject", "To", "Cc"):
        if name in ("Date", "Subject"):
            value = _header_text(msg, name)
        else:
            # Address headers via _addresses: the address parser in email.policy is
            # quadratic on e.g. many comments
            value = ", ".join(_format_address(d, a) if d else a for d, a in _addresses(msg, name))
        if value:
            header_lines.append(f"{name}: {value}")

    plain_part = msg.get_body(("plain",))
    html_part = msg.get_body(("html",))
    orig_html = _part_text(html_part)
    # HTML emails get a text version, so that the text part has the content too
    orig_text = _original_text(msg)

    intro = f"{body}\n\n" if body else ""
    forwarded = f"{intro}" + "\n".join(header_lines) + f"\n\n{orig_text}\n"

    forwarded_html = None
    if orig_html:
        prefix = (f"<div>{_escape_lines(body)}</div><br>\n" if body else "") + (
            f"<div>{_escape_lines(chr(10).join(header_lines))}</div><br>\n"
        )
        opening = _BODY_OPEN_RE.search(orig_html)
        cut = opening.end() if opening else 0
        forwarded_html = orig_html[:cut] + prefix + orig_html[cut:]

    body_parts = [p for p in (plain_part, html_part) if p is not None]
    inline, attached = _forward_parts(msg, body_parts, orig_html)

    return {
        "to": to,
        "subject": subject,
        "body": forwarded,
        "body_html": forwarded_html,
        "cc": cc,
        "attachments": attached or None,
        "inline_parts": inline or None,
    }
