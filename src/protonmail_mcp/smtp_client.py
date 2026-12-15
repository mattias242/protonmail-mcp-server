import copy
import email.policy
import logging
import re
import ssl
import time
from email.header import Header
from email.headerregistry import Address
from email.message import EmailMessage, Message
from email.utils import formatdate, make_msgid, parseaddr
from typing import Sequence

import aiosmtplib

from . import i18n
from . import audit, policy
from .config import Settings, idna_domain
from .email_parser import parse_addresses
from .sanitize import sanitize_text

logger = logging.getLogger(__name__)


# The domain as dot-separated labels without empty labels. The labels cannot
# contain a dot, so the pattern is unambiguous and linear — the earlier form
# [^@\s]+\.[^@\s]+ backtracked quadratically (13 s for an address of 50,000
# characters), and for replies the addresses come from the original's headers.
_EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$')

# A plain sanity limit against obviously wrong subjects (e.g. a whole text pasted
# as the subject). 998 is a limit per line, not per header: the generator folds
# long headers over several lines, so that limit does not apply here.
_MAX_SUBJECT_LENGTH = 10_000


# The categories in sanitize_text, as they are described in the error about hidden characters
_HIDDEN_KINDS = {
    "tag": "taggtecken",
    "bidi": "bidi-styrtecken",
    "bidi_mark": "riktningsmarkeringar",
    "zero_width": "nollbreddstecken",
    "format": "formattecken",
    "control": "kontrolltecken",
    "variation_selector": "variationsväljare",
    "combining_excess": "kombinationstecken",
    "surrogate": "ensamma surrogattecken",
}


# The visible marking of a hidden character in the display ("[U+E0041]")
_VISIBLE_ESCAPE_RE = re.compile(r"\[U\+", re.IGNORECASE)


def _reject_hidden_characters(addr: str, spec: str) -> None:
    """ValueError if the address (addr-spec) contains characters that are not visible.

    Tag characters, bidi controls, zero-width characters and other format
    characters (Cf) are not drawn, so an address with them looks like a
    different address from the one the email goes to. The same characters that
    sanitize.sanitize_text removes from text count, as does the display's
    marking of them ("[U+…]", which an LLM may have copied from get_email). The
    display name is not checked here.
    """
    # The whole string: parseaddr treats "[" as a delimiter and can drop the part
    if _VISIBLE_ESCAPE_RE.search(str(addr)) or _VISIBLE_ESCAPE_RE.search(spec):
        # get_email shows a hidden character in an address as "[U+E0041]"; a
        # copied displayed address is not the address the email came from
        raise ValueError(
            i18n.t(
                'Ogiltig e-postadress: {ascii} innehåller "[U+…]", som är hur get_email visar dolda '
                'tecken i en adress. Den riktiga adressen innehåller alltså dolda tecken och ser ut '
                'som en annan adress än den som visas; sådana adresser vägras, så inget skickas eller '
                'sparas. Fråga användaren vilken adress mejlet ska till.',
                ascii=ascii(addr),
            )
        )
    removed = sanitize_text(spec).removed
    if removed:
        kinds = ", ".join(f"{i18n.t(_HIDDEN_KINDS[k]) if k in _HIDDEN_KINDS else k}: {n}" for k, n in removed.items())
        # ascii(): the hidden characters show as \U000e0041 etc. in the error
        raise ValueError(
            i18n.t(
                'Ogiltig e-postadress: {ascii} innehåller dolda tecken ({kinds}). En sådan adress ser '
                'ut som en annan adress än den som mejlet skulle gå till, så inget skickas eller '
                'sparas. Skriv adressen utan de dolda tecknen.',
                ascii=ascii(addr),
                kinds=kinds,
            )
        )


def _validate_email_addr(addr: str) -> str:
    """Raise ValueError if the address contains CRLF or is invalid.

    Addresses with hidden characters (tag characters, bidi controls, zero-width
    characters, other format characters) are refused. The address is also built
    as an Address object (_to_address), so that an address that passes the
    pattern but cannot be put in an email is refused here as invalid, before
    anything is built or sent.
    """
    if '\r' in addr or '\n' in addr:
        raise ValueError(i18n.t(
                'Ogiltig e-postadress (CRLF): {addr!r}',
                addr=addr,
            ))
    _, parsed = parseaddr(addr)
    _reject_hidden_characters(addr, parsed)
    if not parsed or not _EMAIL_RE.match(parsed):
        raise ValueError(i18n.t(
                'Ogiltig e-postadress: {addr!r}',
                addr=addr,
            ))
    _to_address(addr)
    return addr


class SMTPPartialDeliveryError(aiosmtplib.SMTPException):
    """The server accepted the email for some recipients but refused others.

    aiosmtplib only raises when every recipient is refused; if only some are
    refused, the errors are returned silently. The email HAS then gone to
    ``delivered``, so the caller must not resend to everyone.
    """

    def __init__(self, refused: dict[str, tuple[int, str]], delivered: list[str]) -> None:
        self.refused = refused
        self.delivered = delivered
        details = "; ".join(
            f"{addr} ({code} {text})" for addr, (code, text) in refused.items()
        )
        super().__init__(
            i18n.t(
                "E-posten skickades till {delivered_count} mottagare ({delivered}), men servern "
                "vägrade {refused_count}: {details}. Skicka inte om till alla — de som redan fått "
                "mejlet får det då två gånger.",
                delivered_count=len(delivered),
                delivered=", ".join(delivered),
                refused_count=len(refused),
                details=details,
            )
        )


def _to_address(addr: str) -> Address:
    """Turn a (validated) address string into an Address object.

    The display name is kept as text so that the policy can RFC 2047-encode
    just the name; the address itself must never be encoded. An IDN domain is
    rewritten to punycode (IDNA2008, the same as the allow-list) so that both
    the header and RCPT TO become plain ASCII.
    """
    name, spec = parseaddr(addr)
    local, _, domain = spec.rpartition("@")
    if not domain.isascii():
        try:
            domain = idna_domain(domain)
        except UnicodeError:
            raise ValueError(i18n.t(
                    'Ogiltig e-postadress (domän): {addr!r}',
                    addr=addr,
                )) from None
    try:
        return Address(display_name=name, addr_spec=f"{local}@{domain}")
    except Exception:
        # email.headerregistry raises HeaderParseError (not ValueError) for
        # e.g. an unterminated quoted local part. Without the chain (from None): a
        # stack trace with the address (maybe Bcc) must not end up in the stderr log.
        raise ValueError(i18n.t(
                'Ogiltig e-postadress: {addr!r}',
                addr=addr,
            )) from None


def _set_unstructured(msg: EmailMessage, name: str, value: str) -> None:
    """Set a free-text header (e.g. Subject) so that it survives folding.

    The email.policy folder drops or doubles spaces when it folds long
    non-ASCII values (CPython 3.12). Header instead encodes the whole value as
    adjacent encoded-words, whose whitespace the recipient ignores, and the line
    length is kept under 78 so that the policy does not fold them again.
    """
    if value.isascii():
        msg[name] = value
    else:
        msg.set_raw(name, Header(value, "utf-8", header_name=name).encode(linesep="\r\n"))


def _validate_subject(subject: str) -> str:
    """Raise ValueError if the subject line contains CRLF or is unreasonably long."""
    if '\r' in subject or '\n' in subject:
        raise ValueError(i18n.t('Ämnesraden får inte innehålla radbrytningar'))
    if len(subject) > _MAX_SUBJECT_LENGTH:
        raise ValueError(
            i18n.t(
                'Ämnesraden är för lång (max {MAX_SUBJECT_LENGTH} tecken)',
                MAX_SUBJECT_LENGTH=_MAX_SUBJECT_LENGTH,
            )
        )
    return subject


def _normalize_recipients(value: str | Sequence[str] | None) -> list[str]:
    """Normalize a recipient field (to/cc/bcc) to a flat list of addresses."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


# A hard cap on the number of address entries (To, Cc and Bcc together, before
# deduplication) in a send or draft, whatever PROTONMAIL_MAX_RECIPIENTS says.
# Checked before any address is validated, so that a huge list is not even
# processed. Proton itself accepts far fewer recipients per email.
MAX_RECIPIENT_ENTRIES = 1000


def _recipient_lists(
    to: str | Sequence[str] | None,
    cc: str | Sequence[str] | None,
    bcc: str | Sequence[str] | None,
) -> tuple[list[str], list[str], list[str]]:
    """To, Cc and Bcc as lists; ValueError if together they have more than
    MAX_RECIPIENT_ENTRIES entries."""
    lists = (_normalize_recipients(to), _normalize_recipients(cc), _normalize_recipients(bcc))
    total = sum(len(lst) for lst in lists)
    if total > MAX_RECIPIENT_ENTRIES:
        raise ValueError(
            i18n.t(
                'Mottagarlistan har för många adresser ({total} i To, Cc och Bcc tillsammans; högst '
                '{MAX_RECIPIENT_ENTRIES}). Inget mejl skickades eller sparades.',
                total=total,
                MAX_RECIPIENT_ENTRIES=MAX_RECIPIENT_ENTRIES,
            )
        )
    return lists


def _unique_recipients(addrs: Sequence[str]) -> list[str]:
    """The addresses without duplicates, ignoring case; the first occurrence is
    kept. That is the list RCPT TO gets and PROTONMAIL_MAX_RECIPIENTS counts, so
    that a repeated address (or the same address in other case) does not become
    several recipients in Bridge."""
    unique: list[str] = []
    seen: set[str] = set()
    for addr in addrs:
        key = addr.lower()
        if key not in seen:
            seen.add(key)
            unique.append(addr)
    return unique


def _build_message(
    *,
    from_addr: str,
    to_list: list[str],
    subject: str,
    body: str,
    body_html: str | None = None,
    cc_list: list[str] | None = None,
    reply_to: str | None = None,
    additional_headers: dict[str, str] | None = None,
    attachments: Sequence[Message] | None = None,
    inline_parts: Sequence[Message] | None = None,
) -> EmailMessage:
    """Build a MIME message without requiring an SMTP connection.

    Built with the modern policy (email.policy.SMTP): it only encodes display
    names with non-ASCII characters, never the whole address header.

    ``attachments`` and ``inline_parts`` are finished MIME parts (e.g. from an
    email being forwarded) and are attached unchanged. Inline parts, such as
    images the HTML version points to with cid:, are put in a multipart/related
    together with the HTML part; without an HTML version they become ordinary attachments.
    """
    msg = EmailMessage(policy=email.policy.SMTP)
    msg.set_content(body)
    attached = list(attachments or [])
    if body_html:
        msg.add_alternative(body_html, subtype="html")
        if inline_parts:
            html_part = msg.get_body(("html",))
            html_part.make_related()
            for part in inline_parts:
                html_part.attach(part)
    else:
        attached = list(inline_parts or []) + attached
    if attached:
        msg.make_mixed()
        for part in attached:
            msg.attach(part)

    sender = _to_address(from_addr)
    msg["From"] = sender
    # To is optional per RFC 5322, but must not be empty if it is present
    if to_list:
        msg["To"] = [_to_address(a) for a in to_list]
    _set_unstructured(msg, "Subject", subject)
    msg["Date"] = formatdate(localtime=True)
    # Without domain make_msgid() uses the machine's host name (getfqdn), which
    # leaks the local network's name to the recipients
    msg["Message-ID"] = make_msgid(domain=sender.domain or "localhost")
    if cc_list:
        msg["Cc"] = [_to_address(a) for a in cc_list]
    if reply_to:
        msg["Reply-To"] = _to_address(reply_to)
    if additional_headers:
        for key, value in additional_headers.items():
            msg[key] = value

    return msg


# Address headers in a finished message (draft) are parsed with email.policy,
# whose parser is superlinear; normal headers are far below a kilobyte.
_MAX_ADDRESS_HEADER_CHARS = 50_000


def _header_addr_specs(msg: Message, name: str) -> list[str]:
    """Every address (addr-spec) in an address header, also invalid ones.

    Parsed structurally with email.policy: RFC 2047 words are only decoded in
    the display name, so an encoded comma or "<…>" in a name does not become a
    recipient. An entry that cannot be parsed is included as it is (e.g. "<>"),
    so that the validation rejects it instead of it silently disappearing from
    the recipient list.
    """
    specs: list[str] = []
    for key, value in msg.raw_items():
        if key.lower() != name.lower():
            continue
        text = str(value)
        if len(text) > _MAX_ADDRESS_HEADER_CHARS:
            raise ValueError(i18n.t(
                    '{name}-headern är orimligt stor ({len} tecken)',
                    name=name,
                    len=len(text),
                ))
        if not text.isascii():
            # Raw UTF-8 headers (RFC 6532) come as surrogate escapes
            data = text.encode("utf-8", "surrogateescape")
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
        try:
            header = email.policy.SMTP.header_fetch_parse(key, text)
            specs.extend(address.addr_spec for address in header.addresses)
        except Exception as exc:  # the parser can crash on broken addresses (e.g. IndexError)
            raise ValueError(i18n.t(
                    'Ogiltig e-postadress i {name}: {text!r}',
                    name=name,
                    text=text,
                )) from exc
    return specs


_RECIPIENT_HEADERS = (("to", "To"), ("cc", "Cc"), ("bcc", "Bcc"))
_INTERNAL_HEADER_PREFIX = "x-pm-"


def _strip_internal_headers(msg: Message) -> None:
    """Remove Proton's internal headers (X-Pm-Internal-Id, X-Pm-Gluon-Id,
    X-Pm-Date, X-Pm-Origin, X-Pm-Content-Encryption …) from a draft being sent.

    Bridge sets them when the draft is shown in Drafts (pkg/message/build.go)
    but does not read them on SMTP. For recipients with PGP/MIME, Bridge sends
    the whole MIME text with headers (createSendReq → AddMIMEPackage), so they
    could otherwise go out with Proton's internal ids.
    """
    for name in {k for k in msg.keys() if k.lower().startswith(_INTERNAL_HEADER_PREFIX)}:
        del msg[name]


def prepared_recipients(msg: Message) -> dict[str, list[str]]:
    """The recipients in a finished message (draft), exactly as get_email shows them.

    The review before send_draft is done with get_email, which parses To, Cc
    and Bcc with email_parser.parse_addresses and only shows the first header
    of each. The same parsing is used here, so that the email goes to exactly
    the addresses that were shown. So that no address can be hidden from the
    review, the message is refused (ValueError, nothing is sent) if
    - an address header occurs more than once, or
    - the structural address parser (_header_addr_specs) gives other addresses
      than the display's parsing, e.g. with a comma in a comment
      ("a@x.se (Lastname, Firstname)"), which the display cannot parse.

    Returns {"to": [...], "cc": [...], "bcc": [...]} with the bare addresses
    that RCPT TO gets (IDN domains as punycode).
    """
    result: dict[str, list[str]] = {}
    for key, name in _RECIPIENT_HEADERS:
        values = [value for k, value in msg.raw_items() if k.lower() == key]
        if len(values) > 1:
            raise ValueError(
                i18n.t(
                    'Utkastet har {len} {name}-rubriker. get_email visar bara den första, så utkastet '
                    'skickas inte — skriv om det med update_draft.',
                    len=len(values),
                    name=name,
                )
            )
        structural = _header_addr_specs(msg, name)
        shown = [addr for _, addr in parse_addresses(values[0])] if values else []
        for addr in structural + shown:
            _validate_email_addr(addr)
        if shown != structural:
            raise ValueError(
                i18n.t(
                    '{name}-rubriken kan inte tolkas entydigt: get_email visar {v}, men rubriken '
                    'innehåller {structural}. Utkastet skickas inte — skriv om adresserna med update_draft.',
                    name=name,
                    v=shown or i18n.t('inga adresser'),
                    structural=structural,
                )
            )
        result[key] = [_to_address(addr).addr_spec for addr in shown]
    if not any(result.values()):
        raise ValueError(i18n.t('Meddelandet saknar mottagare (To, Cc och Bcc är tomma)'))
    return result


class SMTPClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # The clock for PROTONMAIL_MAX_SENDS_PER_HOUR (replaced in tests)
        self._clock = time.monotonic
        self._rate = policy.SendRateLimiter(lambda: self._clock())
        self._ssl_ctx = ssl.create_default_context()
        self._ssl_ctx.check_hostname = False

        if settings.verify_ssl and settings.smtp_ca_cert:
            # Pinna Bridge-certifikatet
            self._ssl_ctx.verify_mode = ssl.CERT_REQUIRED
            self._ssl_ctx.load_verify_locations(cafile=settings.smtp_ca_cert)
        elif settings.verify_ssl:
            self._ssl_ctx.verify_mode = ssl.CERT_REQUIRED
        else:
            # The default Bridge mode: self-signed certificate
            self._ssl_ctx.verify_mode = ssl.CERT_NONE

    @property
    def account_address(self) -> str:
        """The account's address, that is the sender of everything that is sent."""
        return self._settings.username

    async def send_email(
        self,
        to: str | Sequence[str],
        subject: str,
        body: str,
        body_html: str | None = None,
        cc: str | Sequence[str] | None = None,
        bcc: str | Sequence[str] | None = None,
        reply_to: str | None = None,
        additional_headers: dict[str, str] | None = None,
        attachments: Sequence[Message] | None = None,
        inline_parts: Sequence[Message] | None = None,
    ) -> bool:
        _validate_subject(subject)

        to_list, cc_list, bcc_list = _recipient_lists(to, cc, bcc)

        for addr in to_list + cc_list + bcc_list:
            _validate_email_addr(addr)
        if reply_to:
            _validate_email_addr(reply_to)

        msg = _build_message(
            from_addr=self._settings.username,
            to_list=to_list,
            subject=subject,
            body=body,
            body_html=body_html,
            cc_list=cc_list,
            reply_to=reply_to,
            additional_headers=additional_headers,
            attachments=attachments,
            inline_parts=inline_parts,
        )

        # RCPT TO only gets the bare address (with a punycode domain), once per
        # recipient whatever the case (like send_prepared_message)
        all_recipients = _unique_recipients(
            [_to_address(a).addr_spec for a in to_list + cc_list + bcc_list]
        )
        return await self._deliver(msg, all_recipients)

    async def send_prepared_message(self, msg: Message) -> bool:
        """Send a finished message, e.g. a draft from Drafts.

        The recipients are read from To, Cc and Bcc with prepared_recipients (the
        same parsing get_email shows; duplicate or ambiguous address headers are
        refused) and validated as in send_email. The Bcc header is removed from
        what is sent (the hidden recipients get the email via RCPT TO), but the
        message passed in is not changed. Proton's internal headers (X-Pm-*,
        which Bridge sets on drafts in Drafts) are removed too; References is
        left untouched, since Bridge finds the draft and the original with the
        <id@protonmail.internalid> references there. The same TLS, login and
        error handling as send_email, including SMTPPartialDeliveryError when
        only some recipients are refused.
        """
        recipients = _unique_recipients(
            [rcpt for addrs in prepared_recipients(msg).values() for rcpt in addrs]
        )

        outgoing = copy.deepcopy(msg)
        del outgoing["Bcc"]
        _strip_internal_headers(outgoing)
        return await self._deliver(outgoing, recipients)

    async def _deliver(self, msg: Message, all_recipients: list[str]) -> bool:
        """Send over SMTP with the Bridge login. Every send goes through here.

        The send policy (policy.py: PROTONMAIL_READ_ONLY and others) is checked
        here, before Bridge is contacted, so that no path can send around it.
        """
        fields = {"recipients": list(all_recipients), "message_id": msg.get("Message-ID")}
        try:
            policy.require_send(self._settings, "skicket")
            policy.check_recipient_count(self._settings, all_recipients)
            policy.check_recipients(self._settings, all_recipients)
            # Last: only sends that passed every other check are counted
            self._rate.acquire(self._settings)
            await self._smtp_send(msg, all_recipients)
        except BaseException as exc:
            audit.record(self._settings, "send", result="error", error=exc, **fields)
            raise
        audit.record(self._settings, "send", result="ok", **fields)
        return True

    async def _smtp_send(self, msg: Message, all_recipients: list[str]) -> None:
        """The SMTP send itself; only called from _deliver, after the policy."""
        logger.info(
            "Skickar e-post (%d mottagare) via SMTP %s:%d",
            len(all_recipients),
            self._settings.smtp_host,
            self._settings.smtp_port,
        )
        async with aiosmtplib.SMTP(
            hostname=self._settings.smtp_host,
            port=self._settings.smtp_port,
            use_tls=True,
            tls_context=self._ssl_ctx,
        ) as client:
            await client.login(self._settings.username, self._settings.password)
            errors, _ = await client.send_message(msg, recipients=all_recipients)

        if errors:
            # Only a count here; the addresses (also Bcc) are in the audit log (audit.py)
            logger.warning(
                "E-post skickad men %d av %d mottagare vägrades",
                len(errors),
                len(all_recipients),
            )
            raise SMTPPartialDeliveryError(
                refused={
                    addr: (resp.code, resp.message) for addr, resp in errors.items()
                },
                delivered=[a for a in all_recipients if a not in errors],
            )

        logger.info("E-post skickad")
