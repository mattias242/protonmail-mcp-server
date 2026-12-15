import asyncio
import functools
import logging
import math
import re
import unicodedata
from datetime import date
from email.parser import HeaderParser
from typing import Any

import aioimaplib

from . import i18n
from . import policy
from .config import Settings
from .email_parser import (
    FieldCleaner,
    clean_msg_ids,
    decode_header_value,
    iso_date,
    suspicious_reasons,
)
from .mailbox_names import decode_modified_utf7, describe_mailbox, encode_modified_utf7

logger = logging.getLogger(__name__)

# Format: (\Flags) "delimiter" "name"  or  (\Flags) "delimiter" name;
# the delimiter can also be NIL. The name is a quoted-string (RFC 3501) or an atom.
_LIST_RE = re.compile(
    r'^\(([^)]*)\)\s+(?:"(?:[^"\\]|\\.)*"|NIL)\s+(?:"((?:[^"\\]|\\.)*)"|([^\s"]+))$',
    re.IGNORECASE,
)
_QUOTED_ESCAPE_RE = re.compile(r'\\(.)')
_UID_RE = re.compile(r'\bUID\s+(\d+)\b')
_FLAGS_RE = re.compile(r'FLAGS\s+\(([^)]*)\)')
# aioimaplib removes "* " before untagged responses, but copes if it is still there
_FETCH_START_RE = re.compile(r'^(?:\*\s+)?\d+\s+FETCH\s+\(', re.IGNORECASE)
_LITERAL_END_RE = re.compile(r'\{\d+\}$')
_EXISTS_RE = re.compile(r'^(?:\*\s+)?(\d+)\s+EXISTS\b', re.IGNORECASE)
# The status list last on the STATUS line: '"name" (MESSAGES 5 UNSEEN 1)'. Only it
# is parsed — the mailbox name before it can itself contain e.g. "Messages 0".
_STATUS_ITEMS_RE = re.compile(r'\(([^()]*)\)\s*$')
# aioimaplib parses the response recursively, one stack frame per line; ~3000 emails
# in one FETCH response give RecursionError and a locked connection
_FETCH_CHUNK_SIZE = 200
# This many of the newest candidates are compared locally against the decoded
# subject and sender (Bridge only searches undecoded headers). 1000 emails take ~4 s.
_LOCAL_SCAN_LIMIT = 1000
# Metadata per email in list_emails and search_emails: the same fields in both
_METADATA_ITEMS = "(UID FLAGS BODY.PEEK[HEADER.FIELDS (DATE FROM TO SUBJECT MESSAGE-ID)])"
# fullmatch: "$" lets a trailing "\n" through, and "\d" matches Unicode digits
_VALID_UID_RE = re.compile(r'[0-9]+')
# Only control characters (CR, LF, NUL etc.) can break out of a quoted-string.
# Backslash and quotes are escaped by _quote_mailbox; "%", "*" and ".." are
# valid names in Proton and have no special meaning outside LIST patterns.
# Lone surrogates cannot be encoded to modified UTF-7.
_VALID_MAILBOX_RE = re.compile(r'[^\x00-\x1F\x7F\uD800-\uDFFF]{1,255}')


def _validate_mailbox(name: str) -> str:
    if not _VALID_MAILBOX_RE.fullmatch(name):
        raise ValueError(i18n.t(
                'Ogiltigt mailbox-namn: {name!r}',
                name=name,
            ))
    return name


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ISO_DATE_RE = re.compile(r'^(\d{4})-(\d{2})-(\d{2})$')
_IMAP_DATE_RE = re.compile(r'^(\d{1,2})-([A-Za-z]{3})-(\d{4})$')
# Control characters (CR, LF, NUL etc.) can end an IMAP command early
_CONTROL_CHAR_RE = re.compile(r'[\x00-\x1F\x7F]')


def _to_imap_date(value: str, field: str = "datum") -> str:
    """Accept only YYYY-MM-DD or DD-Mon-YYYY, always return DD-Mon-YYYY.

    Anything else gives ValueError, since the value is sent unquoted in SEARCH:
    an unknown format makes the server answer BAD, and an appended CRLF becomes a
    command of its own. The month names are English whatever the locale (RFC 3501 date-month).
    """
    text = value.strip()
    iso = _ISO_DATE_RE.match(text)
    imap = _IMAP_DATE_RE.match(text)
    try:
        if iso:
            year, month, day = (int(g) for g in iso.groups())
        elif imap and imap.group(2).capitalize() in _MONTHS:
            day, year = int(imap.group(1)), int(imap.group(3))
            month = _MONTHS.index(imap.group(2).capitalize()) + 1
        else:
            raise ValueError
        date(year, month, day)
    except ValueError:
        raise ValueError(
            i18n.t(
                'Ogiltigt datum för {field}: {value!r} — använd YYYY-MM-DD eller DD-Mon-YYYY',
                field=field,
                value=value,
            )
        ) from None
    return f"{day:02d}-{_MONTHS[month - 1]}-{year:04d}"


def _validate_uid(uid: str) -> str:
    """Raise ValueError if uid is not a plain integer (prevents IMAP sequence-set injection)."""
    if not _VALID_UID_RE.fullmatch(uid):
        raise ValueError(i18n.t(
                'Ogiltigt UID: {uid!r} — måste vara ett heltal',
                uid=uid,
            ))
    return uid


def _escape_imap_string(value: str) -> str:
    """Escape double quotes and backslashes in an IMAP quoted-string (RFC 3501)."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _imap_quoted(value: str, field: str) -> str:
    """Turn a user value into an IMAP quoted-string, or raise ValueError.

    Every free-text value interpolated into an IMAP command must go through here.
    Escaping is not enough: a CR/LF in the value ends the command, and the rest
    of the line runs as a command of its own (aioimaplib checks nothing).
    """
    if _CONTROL_CHAR_RE.search(value):
        raise ValueError(i18n.t(
                '{field} får inte innehålla kontrolltecken (t.ex. radbrytning): {value!r}',
                field=field,
                value=value,
            ))
    return f'"{_escape_imap_string(value)}"'


def _quote_mailbox(name: str) -> str:
    """Validate, encode and quote a readable mailbox name for IMAP.

    The name is encoded to modified UTF-7 (RFC 3501 §5.1.3), so that "Labels/Näs"
    is sent as "Labels/N&AOQ-s", and quoted as a quoted-string.

    Mailbox names that contain characters outside IMAP's "atom" syntax (e.g.
    square brackets or spaces) must be sent quoted, otherwise
    SELECT/STATUS/CREATE/COPY/RENAME fail silently or with an error against some IMAP servers.
    """
    _validate_mailbox(name)
    return f'"{_escape_imap_string(encode_modified_utf7(name))}"'


def _decode(b: bytes | bytearray | str) -> str:
    if isinstance(b, (bytes, bytearray)):
        return b.decode("utf-8", errors="replace")
    return b


def _response_text(resp) -> str:
    """The server's explanation in an IMAP response, e.g. "no such mailbox"."""
    return " ".join(_decode(line) for line in resp.lines).strip()


def _exists(resp) -> int | None:
    """The EXISTS count from a SELECT response, or None if it is missing."""
    for line in resp.lines:
        if isinstance(line, bytearray):
            continue
        m = _EXISTS_RE.search(_decode(line))
        if m:
            return int(m.group(1))
    return None


def _parse_seqnums(resp) -> list[str]:
    if resp.result != "OK" or not resp.lines:
        return []
    line = _decode(resp.lines[0]).strip()
    return [n for n in line.split() if n.isdigit()]


def _parse_list_line(line: str) -> str | None:
    """Extract the readable mailbox name from an IMAP LIST line. Returns None if the line does not match."""
    entry = _parse_list_entry(line)
    return entry[1] if entry else None


def _parse_list_entry(line: str) -> tuple[list[str], str] | None:
    """Extract the attributes and the readable mailbox name from an IMAP LIST line.

    The name is unescaped and decoded from modified UTF-7, so that _quote_mailbox
    gives back exactly the same name. Returns None if the line does not match.
    """
    line = line.strip()
    if not line or line.startswith("command"):
        return None
    m = _LIST_RE.match(line)
    if not m:
        return None
    attributes = m.group(1).split()
    if m.group(2) is not None:
        wire = _QUOTED_ESCAPE_RE.sub(r"\1", m.group(2))
    else:
        wire = m.group(3)
    try:
        return attributes, decode_modified_utf7(wire)
    except ValueError:
        logger.warning("Mappnamnet är inte giltig modified UTF-7, behålls oavkodat: %r", wire)
        return attributes, wire


def _parse_headers(raw: bytes) -> dict[str, str]:
    """Parse raw RFC822 headers into a dict with lower-case keys."""
    # HeaderParser unfolds folded lines (RFC 5322 §2.2.3); the values are
    # otherwise left raw, since get_email_headers is used for analysis;
    # invisible characters are removed in the tool layer (email_parser.clean_raw_headers).
    # Strip per line instead of re.sub(r"\s*\r?\n\s*"), which takes quadratic
    # time on a long run of whitespace without a line break (100,000 spaces: 50 s).
    # Raw 8-bit text (RFC 6532) is decoded before parsing — BytesHeaderParser
    # otherwise turns it into replacement characters.
    result: dict[str, str] = {}
    for k, v in HeaderParser().parsestr(_decode_header_bytes(raw)).items():
        parts = (part.strip() for part in str(v).split("\n"))
        result[k.lower()] = " ".join(part for part in parts if part)
    return result


def _close_transport(client: aioimaplib.IMAP4) -> None:
    transport = getattr(getattr(client, "protocol", None), "transport", None)
    if transport is not None:
        try:
            transport.close()
        except Exception:
            pass


async def _with_timeout(aw, seconds: float):
    """Await aw for at most seconds seconds (asyncio.timeout); TimeoutError otherwise.

    The inner call is awaited directly in the task itself, so a cancellation
    from outside always arrives as CancelledError, even when it comes at the
    same moment as the call finishes. (asyncio.wait_for in Python 3.10/3.11
    swallowed exactly that cancellation, bpo-42130; the tests in
    test_efterfix_l7_avbrott*.py guard against it coming back.)
    """
    async with asyncio.timeout(seconds):
        return await aw


def _serialized(method):
    """Run the IMAP operation under the client's lock.

    The MCP server can receive several tool calls at once, but an IMAP session
    has state (logged in, selected mailbox). Without a lock two calls could log
    in at the same time or switch mailboxes for each other in the middle of a FETCH.
    """
    @functools.wraps(method)
    async def wrapper(self, *args, **kwargs):
        async with self._lock:
            try:
                return await method(self, *args, **kwargs)
            except (asyncio.CancelledError, asyncio.TimeoutError, OSError, aioimaplib.AioImapException):
                # After a timeout or cancellation aioimaplib has pending commands left
                # and the protocol is in an unknown state — start over with a new connection.
                self._discard_connection()
                raise
    return wrapper


class _BridgeProtocol(aioimaplib.IMAP4ClientProtocol):
    """aioimaplib's protocol with two corrections.

    1. aioimaplib 2.0.1 does line.replace(b'* ', b'') on the whole untagged
       line, so the LIST line for "Folders/* Viktigt" became "Folders/Viktigt"
       and the name could then not be opened. Here only the leading "* " is
       removed; the rest of _untagged_response is the same as in aioimaplib.
    2. When the connection breaks (Bridge is restarted), waiting commands are
       aborted at once with ConnectionError, and new commands are not sent on
       the dead transport. Otherwise they wait out the whole timeout and the
       error becomes aioimaplib's raw CommandTimeout.
    """

    lost: ConnectionError | None = None

    def connection_lost(self, exc: Exception | None) -> None:
        reason = f": {exc}" if exc else ""
        self.lost = ConnectionError(i18n.t('Anslutningen till ProtonMail Bridge bröts{reason}', reason=reason))
        for command in [self.pending_sync_command, *self.pending_async_commands.values()]:
            # Command has no public way to fail; _exception is what
            # aioimaplib itself uses for CommandTimeout
            if command is not None and not command._event.is_set():
                command._exception = ConnectionError(
                    i18n.t(
                        'Anslutningen till ProtonMail Bridge bröts under {name}{reason} — försök igen, nästa '
                        'anrop ansluter på nytt',
                        name=command.name,
                        reason=reason,
                    )
                )
                command.close(b"connection lost", "NO")
        super().connection_lost(exc)

    def send(self, line: str, scrub: str = None) -> None:
        if self.lost is not None:
            raise ConnectionError(
                i18n.t('{lost} — försök igen, nästa anrop ansluter på nytt', lost=self.lost)
            )
        super().send(line, scrub=scrub)

    def _untagged_response(self, line: bytes):
        if line.startswith(b"* "):
            line = line[2:]
        if self.pending_sync_command is not None:
            self.pending_sync_command.append_to_resp(line)
            return self.pending_sync_command
        match = aioimaplib.aioimaplib.message_data_re.match(line)
        if match:
            cmd_name, text = match.group(1), match.string
        else:
            cmd_name, _, text = line.partition(b" ")
        command = self.pending_async_commands.get(cmd_name.decode().upper())
        if command is not None:
            command.append_to_resp(text)
            return command
        # NOOP is asynchronous, and the server can send unsolicited untagged responses
        command = self.pending_async_commands.get("NOOP")
        if command is not None:
            command.append_to_resp(line)
        else:
            logger.debug("Ignorerat otaggat svar: %r", line)
        return command


def _use_bridge_protocol(client) -> None:
    """Let a newly created aioimaplib.IMAP4 use _BridgeProtocol.

    IMAP4 creates the protocol itself, and the connection takes it via
    `lambda: self.protocol`, so the class swap on the instance holds all the way.
    Test stand-ins (MagicMock) are left untouched.
    """
    protocol = getattr(client, "protocol", None)
    if type(protocol) is aioimaplib.IMAP4ClientProtocol:
        protocol.__class__ = _BridgeProtocol


# aioimaplib's states before login and after logout (the others: AUTH, SELECTED)
_NOT_LOGGED_IN_STATES = (aioimaplib.STARTED, aioimaplib.CONNECTED, aioimaplib.NONAUTH, aioimaplib.LOGOUT)


class IMAPAuthenticationError(Exception):
    """Bridge refused the login (wrong user name/Bridge password, or the account not loaded)."""


class IMAPClient:
    # aioimaplib's timeout per command (greeting, LOGIN, SELECT, SEARCH, ...).
    # Set from PROTONMAIL_IMAP_TIMEOUT: SEARCH in All Mail takes 5–9 s against Bridge.
    timeout: float = 30.0
    # UID STORE/COPY/EXPUNGE, which aioimaplib 2.0.1 runs without any timeout.
    # COPY to a label needs a call to the Proton API, hence the same time.
    uid_timeout: float = 30.0
    # The health check before every call; if NOOP does not answer we reconnect
    noop_timeout: float = 5.0

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.timeout = self.uid_timeout = settings.imap_timeout
        self._client: aioimaplib.IMAP4 | None = None
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        host, port = self._settings.imap_host, self._settings.imap_port
        logger.info("Ansluter till IMAP %s:%d (plain)", host, port)

        def forget_on_connection_lost(_exc: Exception | None) -> None:
            # Bridge restarted or down: let go of the client so that the next call
            # connects at once instead of waiting out the NOOP timeout. In the
            # middle of a call (lock held) the client may stay: its commands give
            # ConnectionError (_BridgeProtocol), and _serialized lets go of it —
            # otherwise the next self._client.x becomes an AttributeError.
            if self._client is client:
                logger.warning("Anslutningen till ProtonMail Bridge bröts")
                if not self._lock.locked():
                    self._client = None

        # Bridge v3 on port 1143 requires plain IMAP (not direct SSL/TLS)
        client = aioimaplib.IMAP4(
            host=host, port=port, timeout=self.timeout, conn_lost_cb=forget_on_connection_lost
        )
        _use_bridge_protocol(client)
        # self._client is only set when the login has succeeded. Otherwise a
        # client gets stuck in NONAUTH, where NOOP succeeds but everything else is rejected, forever.
        try:
            await self._wait_for_socket(client, host, port)
            try:
                await client.wait_hello_from_server()
            except asyncio.TimeoutError:
                raise asyncio.TimeoutError(
                    i18n.t(
                        'ProtonMail Bridge på {host}:{port} skickade ingen hälsning inom {timeout:g} s — körs '
                        'Bridge?',
                        host=host,
                        port=port,
                        timeout=self.timeout,
                    )
                ) from None
            try:
                resp = await client.login(self._settings.username, self._settings.password)
            except asyncio.TimeoutError:
                raise asyncio.TimeoutError(
                    i18n.t('ProtonMail Bridge på {host}:{port} svarade inte på inloggningen inom {timeout:g} s', host=host, port=port, timeout=self.timeout)
                ) from None
            if resp.result != "OK":
                detail = _response_text(resp)
                raise IMAPAuthenticationError(
                    i18n.t(
                        'Inloggningen mot ProtonMail Bridge misslyckades ({result} {detail}) — kontrollera '
                        'PROTONMAIL_USERNAME och Bridge-lösenordet',
                        result=resp.result,
                        detail=detail,
                    )
                )
        except BaseException:
            # Also CancelledError: close the socket so that no half-logged-in session remains
            _close_transport(client)
            raise
        self._client = client
        logger.info("IMAP inloggad som %s", self._settings.username)

    async def _wait_for_socket(self, client: aioimaplib.IMAP4, host: str, port: int) -> None:
        """Await the TCP connection so that "connection refused" shows at once.

        Otherwise wait_hello_from_server waits out the whole timeout and the error
        from aioimaplib's connection task is never fetched. _client_task is private
        in aioimaplib, hence the careful access.
        """
        task = getattr(client, "_client_task", None)
        if not isinstance(task, asyncio.Future):
            return
        try:
            await _with_timeout(task, self.timeout)
        except (OSError, asyncio.TimeoutError) as exc:
            reason = str(exc) or type(exc).__name__
            raise ConnectionError(
                i18n.t('Kan inte nå ProtonMail Bridge på {host}:{port} — körs Bridge? ({reason})', host=host, port=port, reason=reason)
            ) from exc

    async def disconnect(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.logout()
            except Exception:
                pass
            finally:
                _close_transport(client)

    def _discard_connection(self) -> None:
        """Let go of the connection and close its socket; the next call reconnects."""
        client, self._client = self._client, None
        if client is not None:
            _close_transport(client)

    async def _select(self, mailbox: str):
        resp = await self._client.select(_quote_mailbox(mailbox))
        if resp.result != "OK":
            # Bridge (and aioimaplib) stay in the previous mailbox after a failed
            # SELECT, contrary to RFC 3501 §6.3.1, so the next command would hit the
            # wrong mailbox. CLOSE would expunge there and UNSELECT is missing — discard the connection.
            self._discard_connection()
            detail = _response_text(resp)
            raise ValueError(
                i18n.t('Mappen finns inte eller kan inte väljas: {mailbox!r}', mailbox=mailbox)
                + (f" ({detail})" if detail else "")
            )
        if _exists(resp) == 0:
            await self._refuse_container(mailbox)
        return resp

    async def _refuse_container(self, mailbox: str) -> None:
        """Raise ValueError if mailbox is a \\Noselect container (Folders, Labels).

        Bridge answers OK with 0 emails to SELECT and STATUS of the containers, so
        they look like empty mailboxes. The attributes are only in LIST, and LIST
        is only asked when the mailbox looks empty, so ordinary calls cost no extra
        round trip. The check relies on the server's own attributes — the same
        source as selectable in list_mailboxes — instead of a list of known names.
        If LIST is refused it cannot be decided, and then the empty answer stands.
        """
        resp = await self._client.list('""', _quote_mailbox(mailbox))
        if resp.result != "OK":
            logger.warning("LIST för %r nekades, kan inte avgöra om det är en behållare", mailbox)
            return
        for line in resp.lines:
            entry = _parse_list_entry(_decode(line))
            # "*" and "%" in the name are wildcards in LIST: only exactly the same name counts
            if entry and entry[1] == mailbox and not describe_mailbox(mailbox, entry[0])["selectable"]:
                raise ValueError(
                    i18n.t(
                        '{mailbox} är en behållare, inte en mapp, och innehåller inga mejl. Ange en mapp under '
                        'den (t.ex. {mailbox}/…); list_mailboxes visar vilka som går att öppna (selectable: '
                        'true).',
                        mailbox=mailbox,
                    )
                )

    async def _uid(self, command: str, *args: str):
        """UID STORE/COPY/EXPUNGE with a timeout. UID FETCH already has aioimaplib's own."""
        try:
            return await _with_timeout(self._client.uid(command, *args), self.uid_timeout)
        except asyncio.TimeoutError:
            raise asyncio.TimeoutError(
                i18n.t('ProtonMail Bridge svarade inte på UID {upper} inom {uid_timeout:g} s', upper=command.upper(), uid_timeout=self.uid_timeout)
            ) from None

    async def _ensure_connected(self) -> None:
        # NOOP is allowed in NONAUTH, so NOOP alone does not show that the client is logged in
        protocol = getattr(self._client, "protocol", None) if self._client is not None else None
        state = getattr(protocol, "state", None)
        if state in _NOT_LOGGED_IN_STATES:
            logger.warning("IMAP-klienten är inte inloggad (%s) — återansluter", state)
            self._discard_connection()
        elif isinstance(getattr(protocol, "lost", None), ConnectionError):
            logger.warning("Anslutningen till ProtonMail Bridge är bruten — återansluter")
            self._discard_connection()
        if self._client is None:
            await self.connect()
            return
        try:
            await _with_timeout(self._client.noop(), self.noop_timeout)
        except Exception:
            logger.warning("IMAP NOOP misslyckades — återansluter")
            self._discard_connection()
            await self.connect()

    async def _list(self, pattern: str) -> list[tuple[list[str], str]]:
        """LIST "" <pattern> as (attributes, readable name). pattern is already quoted.

        Raises ValueError if Bridge does not answer OK: a refused LIST must not
        look like a mailbox without folders.
        """
        resp = await self._client.list('""', pattern)
        _require_ok(resp, i18n.t('Listningen av mappar'))
        entries = []
        for line in resp.lines:
            entry = _parse_list_entry(_decode(line))
            if entry and entry[1]:
                entries.append(entry)
        return entries

    @_serialized
    async def list_mailboxes(self) -> list[dict[str, Any]]:
        await self._ensure_connected()
        return [describe_mailbox(name, attributes) for attributes, name in await self._list("*")]

    @_serialized
    async def list_messages(
        self, mailbox: str, page: int = 1, page_size: int = 20
    ) -> dict[str, Any]:
        _quote_mailbox(mailbox)
        await self._ensure_connected()
        select_resp = await self._select(mailbox)

        exists = _exists(select_resp) or 0

        if page < 1 or page_size < 1:
            raise ValueError(i18n.t(
                    'page och page_size måste vara >= 1 (fick page={page}, page_size={page_size})',
                    page=page,
                    page_size=page_size,
                ))

        total_pages = math.ceil(exists / page_size) if exists > 0 else 0

        # Compute the sequence range for newest-first pagination. A page past
        # the end is empty — otherwise max(1, ...) below would give the oldest email.
        offset = (page - 1) * page_size
        if offset >= exists:
            return {
                "messages": [],
                "total": exists,
                "page": page,
                "pages": total_pages,
                "has_more": False,
            }

        stop = exists - offset
        start = max(1, stop - page_size + 1)

        fetch_resp = await self._client.fetch(f"{start}:{stop}", _METADATA_ITEMS)
        # A refused FETCH must not look like an empty page
        _require_ok(fetch_resp, i18n.t('Hämtningen av sida {page} i {mailbox}', page=page, mailbox=mailbox))

        msgs = _sort_newest_first(_parse_fetch_metadata(fetch_resp.lines))
        return {
            "messages": msgs,
            "total": exists,
            "page": page,
            "pages": total_pages,
            "has_more": page < total_pages,
        }

    @_serialized
    async def get_message(self, mailbox: str, uid: str) -> bytes | None:
        safe_uid = _validate_uid(uid)
        _quote_mailbox(mailbox)
        await self._ensure_connected()
        await self._select(mailbox)
        resp = await self._client.uid("fetch", safe_uid, "BODY.PEEK[]")
        # NO/BAD is a server error, not "does not exist": None only means
        # that the response was OK but lacked the message
        _require_ok(resp, i18n.t('Hämtningen av UID {safe_uid} i {mailbox}', safe_uid=safe_uid, mailbox=mailbox))
        # lines[0] = "SEQNUM FETCH (BODY[] {SIZE}"
        # lines[1] = bytearray with raw email
        for line in resp.lines:
            if isinstance(line, bytearray) and len(line) > 10:
                return bytes(line)
        return None

    @_serialized
    async def search_messages(
        self,
        mailbox: str,
        from_addr: str | None = None,
        subject: str | None = None,
        since: str | None = None,
        before: str | None = None,
        unseen: bool | None = None,
        max_results: int = 50,
        *,
        to_addr: str | None = None,
        cc_addr: str | None = None,
        text: str | None = None,
        body: str | None = None,
        flagged: bool | None = None,
        answered: bool | None = None,
        larger_than: int | None = None,
        smaller_than: int | None = None,
        has_attachment: bool | None = None,
    ) -> dict[str, Any]:
        """Search the mailbox and return the newest hits with metadata.

        Bridge compares SUBJECT, FROM, TO and CC against the undecoded header
        values, so "ä" or a word in a B-encoded subject never matches on the
        server. The server therefore only searches on date, flags, size and body
        text, and subject/sender/recipients are compared locally against decoded
        values for the _LOCAL_SCAN_LIMIT newest candidates. If every term is
        ASCII, the server may also look among older emails, where it at least
        finds hits in undecoded headers.

        text (IMAP TEXT, the whole message) and body (IMAP BODY, the body text)
        are searched on the server; see _text_search_criteria for how åäö is handled.

        has_attachment is decided locally from BODYSTRUCTURE: a part with
        Content-Disposition attachment is an attachment, an inline image is not.
        Bridge builds every email with attachments as multipart/mixed (verified
        live), so BODYSTRUCTURE is only fetched for multipart emails, and with
        has_attachment=True the server only searches among them.

        Returns a dict with messages (newest first, at most max_results), total
        (number of hits found; a lower bound when complete is False),
        has_more, complete (all candidates were checked) and note.
        """
        # Validate everything before anything is sent to the server
        if max_results < 1:
            raise ValueError(i18n.t(
                    'max_results måste vara >= 1 (fick {max_results})',
                    max_results=max_results,
                ))
        terms: list[tuple[str, str]] = []  # (field in metadata, search term)
        text_criteria: list[str] = []
        if from_addr:
            text_criteria += ["FROM", _imap_quoted(from_addr, "from_addr")]
            terms.append(("from", from_addr))
        if subject:
            text_criteria += ["SUBJECT", _imap_quoted(subject, "subject")]
            terms.append(("subject", subject))
        if to_addr:
            text_criteria += ["TO", _imap_quoted(to_addr, "to_addr")]
            terms.append(("to", to_addr))
        if cc_addr:
            text_criteria += ["CC", _imap_quoted(cc_addr, "cc_addr")]
            terms.append(("cc", cc_addr))
        criteria: list[str] = []
        if since:
            criteria += ["SINCE", _to_imap_date(since, "since")]
        if before:
            criteria += ["BEFORE", _to_imap_date(before, "before")]
        criteria += _flag_criteria(unseen, "SEEN", "UNSEEN", negate_true=True)
        criteria += _flag_criteria(flagged, "FLAGGED", "UNFLAGGED")
        criteria += _flag_criteria(answered, "ANSWERED", "UNANSWERED")
        if larger_than is not None:
            criteria += ["LARGER", str(_validate_size(larger_than, "larger_than"))]
        if smaller_than is not None:
            criteria += ["SMALLER", str(_validate_size(smaller_than, "smaller_than"))]
        if text:
            criteria += _text_search_criteria("TEXT", text, "text")
        if body:
            criteria += _text_search_criteria("BODY", body, "body")
        _flag_criteria(has_attachment, "", "")  # raises ValueError if it is not bool/None
        if has_attachment is True:
            criteria += ["HEADER", "Content-Type", '"multipart"']
        _quote_mailbox(mailbox)

        await self._ensure_connected()
        await self._select(mailbox)

        candidates = await self._search_seqnums(criteria)
        if not terms and has_attachment is None:
            newest = candidates[-max_results:]
            msgs = _sort_newest_first(await self._fetch_metadata(newest))
            return _search_result(msgs, len(candidates), max_results, complete=True)

        async def local_filter(seqnums: list[str]) -> list[dict[str, Any]]:
            msgs = await self._fetch_metadata(seqnums, content_type=has_attachment is not None)
            return await self._filter_attachments(_filter_messages(msgs, terms), has_attachment)

        window = candidates[-_LOCAL_SCAN_LIMIT:]
        matches = await local_filter(window)
        complete = len(candidates) <= len(window)
        ascii_terms = all(term.isascii() for _, term in terms)
        unchecked = 0
        if not complete and ascii_terms and len(matches) <= max_results:
            # Without subject/address conditions the candidates themselves are the older hits
            raw_hits = await self._search_seqnums(criteria + text_criteria) if text_criteria else candidates
            older = [n for n in raw_hits if int(n) < int(window[0])]
            # Newest first, until there are more hits than max_results
            while older and len(matches) <= max_results:
                chunk, older = older[-_FETCH_CHUNK_SIZE:], older[:-_FETCH_CHUNK_SIZE]
                matches += await local_filter(chunk)
            unchecked = len(older)
            if not terms:
                complete = unchecked == 0

        note = None
        if not complete and not terms:
            note = (
                f"Bilagorna kontrollerades inte för alla {len(candidates)} brev som matchar "
                "övriga villkor, så total är en undre gräns. Begränsa med since eller before."
            )
        elif not complete:
            note = (
                f"Bara de {len(window)} nyaste av {len(candidates)} brev som matchar övriga "
                "villkor jämfördes mot avkodat ämne, avsändare och mottagare. "
            )
            if ascii_terms:
                note += (
                    "Äldre brev söktes på servern, som bara jämför mot okodade headers, "
                    "så äldre träffar i kodade headers kan saknas. "
                )
            note += "Begränsa med since eller before för att söka bland äldre brev."
        return _search_result(
            _sort_newest_first(matches), len(matches), max_results,
            complete=complete, note=note, more=unchecked > 0,
        )

    async def _search_seqnums(self, criteria: list[str]) -> list[str]:
        """Run SEARCH and return the sequence numbers in ascending order (oldest first)."""
        command = " ".join(criteria) or "ALL"
        # Safety net: the values are already validated, but a control character here
        # would end the command early and turn the rest into a new one
        if _CONTROL_CHAR_RE.search(command):
            raise ValueError(i18n.t(
                    'Otillåtet tecken i IMAP-sökkommandot: {command!r}',
                    command=command,
                ))
        resp = await self._client.search(command)
        if resp.result != "OK":
            # Otherwise e.g. an invalid date looks like "no hits"
            raise ValueError(i18n.t(
                    'Sökningen misslyckades ({result}): {response_text}',
                    result=resp.result,
                    response_text=_response_text(resp),
                ))
        return sorted(_parse_seqnums(resp), key=int)

    async def _fetch_metadata(self, seqnums: list[str], content_type: bool = False) -> list[dict[str, Any]]:
        """Fetch UID, FLAGS and search headers in chunks of at most _FETCH_CHUNK_SIZE.

        content_type: also fetch Content-Type (the key "content_type"), which
        _filter_attachments needs and removes again.
        """
        fields = "DATE FROM TO CC SUBJECT MESSAGE-ID" + (" CONTENT-TYPE" if content_type else "")
        extra = ("cc", "content-type") if content_type else ("cc",)
        msgs: list[dict[str, Any]] = []
        for start in range(0, len(seqnums), _FETCH_CHUNK_SIZE):
            chunk = seqnums[start:start + _FETCH_CHUNK_SIZE]
            fetch_resp = await self._client.fetch(
                ",".join(chunk),
                f"(UID FLAGS BODY.PEEK[HEADER.FIELDS ({fields})])",
            )
            if fetch_resp.result != "OK":
                raise ValueError(
                    i18n.t(
                        'Hämtningen av sökträffarna misslyckades ({result}): {response_text}',
                        result=fetch_resp.result,
                        response_text=_response_text(fetch_resp),
                    )
                )
            msgs += _parse_fetch_metadata(fetch_resp.lines, extra_headers=extra)
        return msgs

    async def _filter_attachments(
        self, msgs: list[dict[str, Any]], has_attachment: bool | None
    ) -> list[dict[str, Any]]:
        """Keep the emails with (True) or without (False) an attachment; None keeps all.

        Only multipart emails can have attachments in Bridge, so BODYSTRUCTURE is
        only fetched for them. The key content_type is removed from the metadata.
        """
        if has_attachment is not None:
            multipart = [m["uid"] for m in msgs if "multipart" in m.get("content_type", "").lower()]
            with_attachment = await self._fetch_attachment_uids(multipart)
            msgs = [m for m in msgs if (m["uid"] in with_attachment) == has_attachment]
        for m in msgs:
            m.pop("content_type", None)
        return msgs

    async def _fetch_attachment_uids(self, uids: list[str]) -> set[str]:
        """The UIDs among uids (in the selected mailbox) that have at least one attachment per BODYSTRUCTURE."""
        found: set[str] = set()
        for start in range(0, len(uids), _FETCH_CHUNK_SIZE):
            chunk = uids[start:start + _FETCH_CHUNK_SIZE]
            resp = await self._uid("fetch", ",".join(chunk), "(UID BODYSTRUCTURE)")
            _require_ok(resp, i18n.t('Hämtningen av mejlens struktur (BODYSTRUCTURE)'))
            found |= _attachment_uids(resp.lines)
        return found

    @_serialized
    @policy.write_operation("set_flags")
    async def set_flags(self, mailbox: str, uid: str, flags: str, add: bool) -> bool:
        safe_uid = _validate_uid(uid)
        _quote_mailbox(mailbox)
        await self._ensure_connected()
        await self._select(mailbox)
        await self._require_uid(mailbox, safe_uid)
        action = "+FLAGS" if add else "-FLAGS"
        resp = await self._uid("store", safe_uid, action, flags)
        _require_ok(resp, i18n.t('Ändringen av flaggorna på UID {safe_uid} i {mailbox}', safe_uid=safe_uid, mailbox=mailbox))
        return True

    @_serialized
    @policy.write_operation("move_message", destructive=True)
    async def move_message(self, mailbox: str, uid: str, target: str) -> bool | dict[str, Any]:
        """Move an email with UID MOVE. Raises ValueError if the move is rejected or fails.

        To a label (Labels/…) the label is added and the email stays in the
        source mailbox. Starred is rejected as a target: Bridge then removes the
        email from the source mailbox (starring is the flag \\Flagged). If the
        email is already in Trash/Drafts and that is the target, nothing is done, see _move.
        """
        return await self._move(mailbox, uid, target)

    async def _move(self, mailbox: str, uid: str, target: str) -> bool | dict[str, Any]:
        """UID MOVE of one email. True, or an answer with "note" if the email was already in target.

        If the email is already in Trash/Drafts (the same Proton email in another
        view, e.g. the Sent copy of an email to yourself), no move is sent: Bridge
        would then delete it permanently (imap_bulk.already_in_target).
        The answer becomes {"ok": [uid], "failed": [], "note": explanation}.
        """
        safe_uid = _validate_uid(uid)
        _quote_mailbox(mailbox)
        quoted_target = _quote_mailbox(target)
        _check_move(mailbox, target)
        await self._ensure_connected()
        await self._select(mailbox)
        await self._require_uid(mailbox, safe_uid)
        from . import imap_bulk  # imap_bulk builds on this module

        skipped, unclear = await imap_bulk.already_in_target(self, mailbox, [safe_uid], target)
        if unclear:
            raise ValueError(unclear[0]["error"])
        if skipped:
            return {
                "ok": [safe_uid], "failed": [],
                "note": imap_bulk.already_there_note([safe_uid], mailbox, target),
            }
        resp = await self._uid("move", safe_uid, quoted_target)
        _require_ok(resp, i18n.t('Flytten av UID {safe_uid} från {mailbox} till {target}', safe_uid=safe_uid, mailbox=mailbox, target=target))
        return True

    @_serialized
    @policy.write_operation("delete_message", destructive=True)
    async def delete_message(self, mailbox: str, uid: str, permanent: bool = False) -> bool | dict[str, Any]:
        """Move an email to Trash, or delete it permanently from Trash/Drafts.

        If the email is already in Trash (in another view) it is not moved, see _move.

        Permanent deletion is done with UID STORE \\Deleted + UID EXPUNGE on exactly
        that UID, never with EXPUNGE on the whole mailbox.
        """
        safe_uid = _validate_uid(uid)
        key = _mailbox_key(mailbox)
        if not permanent:
            if key == "trash":
                raise ValueError(
                    i18n.t('Mejlet ligger redan i Trash. Använd permanent=True för att radera det permanent.')
                )
            return await self._move(mailbox, safe_uid, "Trash")

        if key not in _READD_DELETES:
            raise ValueError(
                i18n.t(
                    'Permanent radering görs bara i Trash eller Drafts, inte i {mailbox}. Ta bort mejlet '
                    'utan permanent först, så hamnar det i Trash.',
                    mailbox=mailbox,
                )
            )
        from . import imap_bulk  # imap_bulk builds on this module

        await self._ensure_connected()
        await self._select(mailbox)
        await self._require_uid(mailbox, safe_uid)
        _, failed = await imap_bulk.permanent_delete_found(
            self, mailbox, [safe_uid], i18n.t('Den permanenta raderingen av UID {safe_uid} i {mailbox}', safe_uid=safe_uid, mailbox=mailbox)
        )
        if failed:
            raise ValueError(failed[0]["error"])
        return True

    async def _require_uid(self, mailbox: str, uid: str) -> None:
        """Check that the UID exists in the selected mailbox.

        Bridge answers OK to UID STORE/MOVE/EXPUNGE even for UIDs that do not
        exist, so without the check the tools would report success for nothing.
        """
        resp = await self._uid("fetch", uid, "(UID)")
        _require_ok(resp, i18n.t('Kontrollen av UID {uid} i {mailbox}', uid=uid, mailbox=mailbox))
        for line in resp.lines:
            m = _UID_RE.search(_decode(line))
            if m and int(m.group(1)) == int(uid):
                return
        raise ValueError(
            i18n.t(
                'Inget meddelande med UID {uid} i {mailbox}. UID:n gäller per mapp — kontrollera att '
                'mailbox är samma mapp som UID:t kom från.',
                uid=uid,
                mailbox=mailbox,
            )
        )

    @_serialized
    async def get_message_headers(self, mailbox: str, uid: str) -> dict | None:
        safe_uid = _validate_uid(uid)
        _quote_mailbox(mailbox)
        await self._ensure_connected()
        await self._select(mailbox)
        resp = await self._client.uid(
            "fetch", safe_uid,
            "BODY.PEEK[HEADER.FIELDS (FROM TO CC SUBJECT DATE MESSAGE-ID REPLY-TO)]"
        )
        _require_ok(resp, i18n.t('Hämtningen av rubrikerna för UID {safe_uid} i {mailbox}', safe_uid=safe_uid, mailbox=mailbox))
        for line in resp.lines:
            if isinstance(line, bytearray) and len(line) > 4:
                return _parse_headers(bytes(line))
        return None

    @_serialized
    @policy.write_operation("create_folder")
    async def create_folder(self, name: str) -> bool:
        kind = _check_user_folder(name)
        quoted = _quote_mailbox(name)
        await self._ensure_connected()
        resp = await self._client.create(quoted)
        _require_ok(resp, i18n.t('Att skapa {the_kind} {name}', the_kind=_definite(kind), name=name) + _parent_hint(name))
        return True

    @_serialized
    @policy.write_operation("delete_folder", destructive=True)
    async def delete_folder(self, name: str, force: bool = False) -> bool:
        """Delete a folder or label; refuses if it is not empty, except with force.

        Bridge deletes the folder even when it contains emails, and for a label it
        then disappears from every email — so STATUS is checked first. Bridge does
        not look at subfolders either, so a folder with subfolders does not count
        as empty (LIST "<name>/*").
        """
        kind = _check_user_folder(name)
        quoted = _quote_mailbox(name)
        await self._ensure_connected()
        status = await self._client.status(quoted, "(MESSAGES)")
        _require_ok(status, i18n.t('Kontrollen av {the_kind} {name}', the_kind=_definite(kind), name=name))
        count = _status_messages(status)
        if count is None:
            raise ValueError(i18n.t(
                    'Kunde inte läsa antal mejl i {name}: {response_text}',
                    name=name,
                    response_text=_response_text(status),
                ))
        if count and not force:
            raise ValueError(
                i18n.t(
                    '{The_kind} {name} är inte tom ({count} mejl) och tas inte bort. Med force=True '
                    'tas den bort ändå: mejlen raderas inte, men för en etikett försvinner etiketten från '
                    'alla {count} mejl, och för en mapp ligger mejlen sedan inte kvar i mappen (de finns i '
                    'All Mail).',
                    The_kind=_definite(kind).capitalize(),
                    name=name,
                    count=count,
                )
            )
        if not force:
            await self._refuse_subfolders(name, kind)
        resp = await self._client.delete(quoted)
        _require_ok(resp, i18n.t('Att ta bort {the_kind} {name}', the_kind=_definite(kind), name=name))
        return True

    async def _refuse_subfolders(self, name: str, kind: str) -> None:
        """Raise ValueError if the folder has subfolders, empty or not."""
        # Encoded and quoted like the name; "*" and "%" in the name itself are also
        # wildcards in LIST, hence the prefix check on the answer
        pattern = _quote_mailbox(name)[:-1] + '/*"'
        prefix = name + "/"
        children = sorted(n for _, n in await self._list(pattern) if n.startswith(prefix))
        if children:
            shown = ", ".join(children[:5]) + (" …" if len(children) > 5 else "")
            raise ValueError(
                i18n.t(
                    '{The_kind} {name} har {len} {subfolders} ({shown}) och tas inte bort. Bridge '
                    'kontrollerar inte undermapparna, och vad Proton gör med dem och deras mejl när '
                    'föräldern tas bort är inte känt. Ta bort eller flytta undermapparna först, eller '
                    'använd force=True för att ta bort den ändå.',
                    The_kind=_definite(kind).capitalize(),
                    name=name,
                    len=len(children),
                    subfolders=i18n.t('undermappar') if len(children) != 1 else i18n.t('undermapp'),
                    shown=shown,
                )
            )

    @_serialized
    @policy.write_operation("rename_folder", destructive=True)
    async def rename_folder(self, old_name: str, new_name: str) -> bool:
        old_kind = _check_user_folder(old_name)
        new_kind = _check_user_folder(new_name)
        if old_kind != new_kind:
            raise ValueError(
                i18n.t(
                    'Proton kan inte byta mellan mapp och etikett ({old_name} → {new_name}). Behåll '
                    'prefixet: Folders/ → Folders/ eller Labels/ → Labels/.',
                    old_name=old_name,
                    new_name=new_name,
                )
            )
        quoted_old, quoted_new = _quote_mailbox(old_name), _quote_mailbox(new_name)
        await self._ensure_connected()
        resp = await self._client.rename(quoted_old, quoted_new)
        _require_ok(resp, i18n.t('Namnbytet {old_name} → {new_name}', old_name=old_name, new_name=new_name) + _parent_hint(new_name))
        return True

    @_serialized
    async def get_mailbox_status(self, mailbox: str) -> dict[str, int]:
        quoted = _quote_mailbox(mailbox)
        await self._ensure_connected()
        resp = await self._client.status(quoted, "(MESSAGES UNSEEN)")
        if resp.result != "OK":
            raise ValueError(
                i18n.t(
                    'Mappen finns inte eller kan inte läsas: {mailbox!r} ({response_text})',
                    mailbox=mailbox,
                    response_text=_response_text(resp),
                )
            )
        items = _status_items(resp)
        if items.get("messages") == 0:
            await self._refuse_container(mailbox)
        return {key: items[key] for key in ("messages", "unseen") if key in items}


def _header_matches(value: str, term: str) -> bool:
    """Case-insensitive substring match, like IMAP SEARCH, on decoded text.

    NFC normalisation means that an "ä" written as a + combining diaeresis
    (common from macOS) finds a precomposed "ä" and vice versa.
    """
    def fold(text: str) -> str:
        return unicodedata.normalize("NFC", text).casefold()
    return fold(term) in fold(value)


def _flag_criteria(value: bool | None, true_key: str, false_key: str, negate_true: bool = False) -> list[str]:
    """SEARCH key for a tristate filter: True, False or None (no condition).

    negate_true: the key for True is false_key (unseen=True → UNSEEN).
    """
    if value is None:
        return []
    if not isinstance(value, bool):
        raise ValueError(i18n.t(
                'Filtret måste vara true, false eller null (fick {value!r})',
                value=value,
            ))
    if negate_true:
        value = not value
    return [true_key if value else false_key]


def _validate_size(value: object, field: str) -> int:
    """Size limit in bytes for LARGER/SMALLER: an integer >= 0 (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(i18n.t(
                '{field} måste vara ett heltal >= 0 (byte), fick {value!r}',
                field=field,
                value=value,
            ))
    return value


# At most this many case variants of a search word with åäö are sent to Bridge
_CASE_VARIANTS = 4


def _quoted_printable(text: str) -> str:
    """Non-ASCII characters as Bridge writes them in quoted-printable: ö → =C3=B6."""
    return "".join(
        ch if ch.isascii() else "".join(f"={b:02X}" for b in ch.encode("utf-8"))
        for ch in text
    )


def _text_search_criteria(key: str, value: str, field: str) -> list[str]:
    """SEARCH criteria for TEXT or BODY that find the search word even with åäö.

    Bridge (Gluon) compares the search word with the undecoded message. Bridge
    writes the text parts as quoted-printable in UTF-8 (verified live: 150 of
    150 text parts), so "behöver" is stored as "beh=C3=B6ver" and is never found
    as written. A word without åäö is sent as it is. A word with åäö is sent both
    as it is (8-bit text) and quoted-printable encoded, in a few case variants:
    Bridge only folds ASCII, and "Ö" (=C3=96) is different bytes from "ö"
    (=C3=B6). The variants are combined with OR.

    Limitations (documented in the tool): a word that quoted-printable wraps in
    the middle ("beh=\r\növer") is not found, nor are words in base64-encoded
    parts or HTML entities (&ouml;).
    """
    _imap_quoted(value, field)  # control characters are rejected before anything is built
    term = unicodedata.normalize("NFC", value)
    if term.isascii():
        return [key, _imap_quoted(term, field)]
    forms: list[str] = []
    for variant in (term, term.lower(), term.capitalize(), term.upper())[:_CASE_VARIANTS]:
        for form in (variant, _quoted_printable(variant)):
            # Bridge folds ASCII itself: variants that only differ in ASCII are duplicates
            if not any(_ascii_fold(form) == _ascii_fold(f) for f in forms):
                forms.append(form)
    keys = [[key, _imap_quoted(form, field)] for form in forms]
    criteria: list[str] = []
    for i, pair in enumerate(keys):
        if i < len(keys) - 1:
            criteria.append("OR")
        criteria += pair
    return criteria


def _ascii_fold(text: str) -> str:
    return "".join(ch.lower() if ch.isascii() else ch for ch in text)


# Content-Disposition in BODYSTRUCTURE: ("attachment" ("filename" "x.pdf")) or ("attachment" NIL).
# Requires "(" before, so that a file name or a parameter called "attachment" does not count.
_ATTACHMENT_DISPOSITION_RE = re.compile(r'\(\s*"attachment"\s+(?:\(|NIL\b)', re.IGNORECASE)
_QUOTED_STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')


def _attachment_uids(lines: list) -> set[str]:
    """The UIDs in a FETCH (UID BODYSTRUCTURE) response that have a part with disposition attachment.

    A FETCH response can be split by literals (e.g. a file name with special
    characters); the literal's content is replaced with an empty string so that
    the structure around it is kept.
    """
    responses: list[str] = []
    for line in lines:
        if isinstance(line, bytearray):
            if responses:
                responses[-1] += '""'
            continue
        text = _decode(line).strip()
        if _FETCH_START_RE.match(text):
            responses.append("")
        elif not responses:
            continue
        responses[-1] += _LITERAL_END_RE.sub("", text)
    found = set()
    for response in responses:
        uid = _UID_RE.search(_QUOTED_STRING_RE.sub('""', response))
        if uid and _ATTACHMENT_DISPOSITION_RE.search(response):
            found.add(uid.group(1))
    return found


def _filter_messages(msgs: list[dict[str, Any]], terms: list[tuple[str, str]]) -> list[dict[str, Any]]:
    return [m for m in msgs if all(_header_matches(m[field], term) for field, term in terms)]


def _search_result(
    msgs: list[dict[str, Any]], total: int, max_results: int,
    complete: bool, note: str | None = None, more: bool = False,
) -> dict[str, Any]:
    return {
        "messages": msgs[:max_results],
        "total": total,
        "has_more": total > max_results or more,
        "complete": complete,
        "note": note,
    }


def _sort_newest_first(msgs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort by UID descending. The UID reflects the arrival order in the mailbox,
    unlike the Date header, which the sender sets."""
    return sorted(msgs, key=lambda m: int(m["uid"]) if m["uid"].isdigit() else -1, reverse=True)


def _decode_header_bytes(raw: bytes) -> str:
    """A header block as text: UTF-8 if possible, otherwise latin-1 (loses nothing)."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


# Sender-controlled text in listings: address lines are cleaned except the addresses
# themselves, free text entirely. Identifiers are only shown as ASCII <msg-id>s
# (clean_msg_ids). Other headers (Content-Type …) are left alone.
_METADATA_ADDRESS_HEADERS = frozenset({"from", "to", "cc", "bcc", "reply-to", "sender"})
_METADATA_TEXT_HEADERS = frozenset({"subject", "date"})
_METADATA_ID_HEADERS = frozenset({"message-id", "in-reply-to", "references"})


def _metadata_value(hdrs, name: str, clean: FieldCleaner | None = None) -> str:
    """A header value for the listing, cleaned by kind of header. What is cleaned
    (and invisible characters left in addresses) is counted in clean."""
    clean = clean if clean is not None else FieldCleaner()
    if name in _METADATA_ID_HEADERS:
        return clean.add(name, clean_msg_ids(hdrs.get(name)))
    value = decode_header_value(hdrs.get(name))
    if name in _METADATA_ADDRESS_HEADERS:
        return clean.address_text(name, value)
    if name in _METADATA_TEXT_HEADERS:
        return clean.text(name, value)
    return value


def _parse_fetch_metadata(lines: list, extra_headers: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Parse FETCH responses with UID, FLAGS and header fields.

    extra_headers are more headers (lower case) that are included decoded, with
    "-" replaced by "_" in the key: ("cc", "in-reply-to") → "cc", "in_reply_to".

    Only responses that have the header literal are included: an unsolicited
    flag change from another client (`* 1 FETCH (UID 999 FLAGS (\\Seen))`) ends
    up in the same response but is not an email. The same UID is only included
    once. UID and FLAGS can come both before and after the literal — Bridge puts
    UID after it on UID FETCH.
    """
    messages = []
    seen_uids: set[str] = set()
    i = 0
    while i < len(lines):
        head = lines[i]
        i += 1
        if isinstance(head, bytearray):
            continue
        head_s = _decode(head).strip()
        if not _FETCH_START_RE.match(head_s) or not _LITERAL_END_RE.search(head_s):
            continue

        headers_raw = b""
        if i < len(lines) and isinstance(lines[i], bytearray):
            headers_raw = bytes(lines[i])
            i += 1
        # The rest of the response after the literal, e.g. ")" or " UID 11319)"
        tail_s = ""
        if i < len(lines) and not isinstance(lines[i], bytearray):
            candidate = _decode(lines[i]).strip()
            if not _FETCH_START_RE.match(candidate):
                tail_s = candidate
                i += 1

        meta = f"{_LITERAL_END_RE.sub('', head_s)} {tail_s}"
        uid_m = _UID_RE.search(meta)
        if not uid_m or uid_m.group(1) in seen_uids:
            continue
        uid = uid_m.group(1)
        seen_uids.add(uid)
        flags_m = _FLAGS_RE.search(meta)

        # The email parser handles folded lines; decode_header_value decodes
        # RFC 2047 words (åäö, emoji) and joins line breaks. Raw 8-bit headers
        # (RFC 6532) are decoded first, otherwise "ö" becomes "��"
        hdrs = HeaderParser().parsestr(_decode_header_bytes(headers_raw))

        clean = FieldCleaner()
        meta = {
            "uid": uid,
            "flags": flags_m.group(1).split() if flags_m else [],
            "subject": _metadata_value(hdrs, "subject", clean),
            "from": _metadata_value(hdrs, "from", clean),
            "to": _metadata_value(hdrs, "to", clean),
            "date": (date := _metadata_value(hdrs, "date", clean)),
            "date_iso": iso_date(date),  # comparable and sortable for the client
            "message_id": _metadata_value(hdrs, "message-id", clean),
        }
        for name in extra_headers:
            meta[name.replace("-", "_")] = _metadata_value(hdrs, name, clean)
        # A warning (fixed texts, as in get_email) only when there is something:
        # tag/bidi characters that were removed, invisible characters in an address
        # or an injection pattern in the subject or a display name.
        # The subject and the address lines (the display names) are read by the injection heuristic
        texts = [meta["subject"], meta["from"], meta["to"], meta.get("cc") or ""]
        if reasons := suspicious_reasons(texts, clean):
            meta["suspicious_content"] = reasons
        messages.append(meta)
    return messages


def _require_ok(resp, what: str) -> None:
    if resp.result != "OK":
        raise ValueError(i18n.t(
                '{what} misslyckades ({result}): {response_text}',
                what=what,
                result=resp.result,
                response_text=_response_text(resp),
            ))


def _mailbox_key(name: str) -> str:
    return name.casefold()


def _is_label_view(name: str) -> bool:
    """Labels (Labels/…) and Starred: an email there is also in some folder."""
    key = _mailbox_key(name)
    return key == "starred" or key.startswith("labels/")


# Mailboxes where Bridge deletes permanently when an email that is already there is put there again
_READD_DELETES = ("trash", "drafts")
# If Bridge refuses a permanent deletion with Code=2501, the email can still
# disappear when Bridge fetches the next event from Proton (EventPeriod 20 s +
# jitter 20 s in Bridge's internal/user/user.go). The deletion waits that long,
# with one check per interval.
_GONE_TIMEOUT = 45.0
_GONE_INTERVAL = 3.0


def _check_move(source: str, target: str) -> None:
    """Reject moves that Bridge refuses or that can delete the email permanently."""
    src, dst = _mailbox_key(source), _mailbox_key(target)
    if src == dst:
        raise ValueError(
            i18n.t(
                'Källa och mål är samma mapp ({source}). Bridge tar då först bort mejlet ur mappen och '
                'lägger sedan tillbaka det — i Trash och Drafts raderas det permanent.',
                source=source,
            )
        )
    if "all mail" in (src, dst):
        raise ValueError(
            i18n.t(
                'Bridge tillåter inte flytt till eller från All Mail. Ange mappen där mejlet ligger '
                '(t.ex. INBOX, Archive eller Folders/…) som källa.',
            )
        )
    if {src, dst} == {"inbox", "sent"}:
        raise ValueError(i18n.t('Bridge tillåter inte flytt mellan INBOX och Sent.'))
    if dst == "starred":
        # Bridge counts Starred as a system label: UID MOVE there removes the email
        # from the source mailbox, so it only remains in Starred and All Mail
        raise ValueError(
            i18n.t(
                'Starred är inget mål för flytt: Bridge tar då bort mejlet ur {source}. Stjärnmärkning '
                'görs med flaggan \\Flagged, inte genom att flytta mejlet — använd flag_email (och '
                'unflag_email för att ta bort stjärnan).',
                source=source,
            )
        )
    if dst in _READD_DELETES and _is_label_view(source):
        raise ValueError(
            i18n.t(
                'Flytt till {target} från {source} avvisas: mejlet kan redan ligga i {target}, och då '
                'raderar Bridge det permanent. Ange mappen där mejlet ligger (t.ex. INBOX, Archive '
                'eller Folders/…) som källa.',
                target=target,
                source=source,
            )
        )


# A "/" that is not escaped with a backslash separates levels in the name
_LEVEL_SEP_RE = re.compile(r'(?<!\\)/')


def _check_user_folder(name: str) -> str:
    """Check that the name is a folder or label of your own in Proton.

    Returns "mapp" for Folders/… and "etikett" for Labels/…. Bridge refuses
    CREATE/RENAME/DELETE for everything else, without an explanation.
    """
    for prefix, kind in (("Folders/", "mapp"), ("Labels/", "etikett")):
        if name.startswith(prefix) and name[len(prefix):]:
            if kind == "etikett" and _LEVEL_SEP_RE.search(name[len(prefix):]):
                raise ValueError(
                    i18n.t(
                        'Underetiketter finns inte i Proton: {name!r}. Etiketter ligger bara direkt under '
                        'Labels/ (t.ex. Labels/Kunder). Använd Folders/… för en mapphierarki.',
                        name=name,
                    )
                )
            return kind
    raise ValueError(
        i18n.t(
            "Ogiltigt namn {name!r}: egna mappar måste börja med 'Folders/' (t.ex. "
            "'Folders/Projekt') och etiketter med 'Labels/' (t.ex. 'Labels/Kvitton'). "
            'Systemmapparna (INBOX, Trash, All Mail …) kan inte skapas, döpas om eller tas bort.',
            name=name,
        )
    )


def _definite(kind: str) -> str:
    """\"mappen\" or \"etiketten\" (kind from _check_user_folder) in the configured language."""
    return i18n.t("mappen") if kind == "mapp" else i18n.t("etiketten")


def _parent_hint(name: str) -> str:
    """The explanation when a subfolder could not be created: the parent must exist."""
    parts = _LEVEL_SEP_RE.split(name)
    if name.startswith("Folders/") and len(parts) > 2:
        return i18n.t(' (för en undermapp måste {parent} redan finnas)', parent='/'.join(parts[:-1]))
    return ""


def _status_items(resp) -> dict[str, int]:
    """The status list from a STATUS response, e.g. {"messages": 5, "unseen": 1}.

    Only the closing parenthesis on the line is parsed, never the mailbox name
    before it, and never a literal (bytearray), which can also only be the name.
    """
    items: dict[str, int] = {}
    for line in resp.lines:
        if isinstance(line, bytearray):
            continue
        m = _STATUS_ITEMS_RE.search(_decode(line))
        if not m:
            continue
        tokens = m.group(1).split()
        for key, value in zip(tokens[::2], tokens[1::2]):
            if value.isascii() and value.isdigit():
                items.setdefault(key.lower(), int(value))
    return items


def _status_messages(resp) -> int | None:
    """MESSAGES from a STATUS response, or None if it is missing."""
    return _status_items(resp).get("messages")
