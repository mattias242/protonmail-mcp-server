"""Watching for new mail with IMAP IDLE (RFC 2177).

MailWatcher keeps its OWN connection to Bridge per watched mailbox
(PROTONMAIL_WATCH_MAILBOXES, at most five). A connection in IDLE is busy and
cannot run other commands, so the tools' shared IMAPClient (with its lock) is
never used here. Each connection is an IMAPClient of its own, so login,
timeouts, error messages and _BridgeProtocol are the same as for the tools.

Per mailbox, in a background task:
1. Log in and select the mailbox. The first time, UIDNEXT - 1 becomes the
   high-water mark: emails that already existed do not count as new.
2. IDLE. Bridge (like RFC 2177) disconnects an IDLE after 29 minutes, so it
   is ended with DONE and restarted every DEFAULT_RENEW_SECONDS.
3. After every IDLE round (EXISTS/RECENT or renewal): DONE, UID SEARCH for
   UIDs above the high-water mark and fetch their metadata with BODY.PEEK
   (nothing is marked as read), with the same parser as list_emails. Put them
   in the event queue and call the listeners, each round as a task of its own
   that the watcher does not wait for. Back to 2.
   Bridge sends queued updates in the response to the next command and never
   again: an EXISTS in the response to UID SEARCH/FETCH (which aioimaplib
   otherwise drops) or in the IDLE queue for the round being ended therefore
   counts as "a new email may have arrived", and the search is repeated
   before the next IDLE.
4. If the connection breaks (Bridge is restarted), a new attempt is made after
   BACKOFF_INITIAL seconds, then twice as long up to BACKOFF_MAX. The wait
   only starts over once an IDLE round has finished: if Bridge refuses IDLE
   or breaks it at once, it still grows. The mailbox counts as watched
   (is_watching) only once Bridge has confirmed IDLE.
   On reconnection, what arrived during the outage is fetched. If UIDVALIDITY
   has changed, the old UIDs no longer apply: the high-water mark and the
   queue are reset and UIDNEXT - 1 becomes the new mark. Emails that arrived
   during the outage are then looked up by arrival time (INTERNALDATE since
   the watcher was last in step, with RECOVER_MARGIN for Bridge's delay),
   except those already reported (same Message-ID). The tools show them, with
   a note about the change, the next time they ask (recovered).

Nothing here may crash the server: errors are logged (to stderr) and lead to
a new attempt. start() does not wait for Bridge.
"""
from __future__ import annotations

import asyncio
import logging
import re
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from aioimaplib.aioimaplib import STOP_WAIT_SERVER_PUSH, Abort

from . import i18n
from .config import Settings
from .imap_client import (
    _FETCH_CHUNK_SIZE,
    _METADATA_ITEMS,
    _MONTHS,
    IMAPClient,
    _BridgeProtocol,
    _close_transport,
    _decode,
    _exists,
    _parse_fetch_metadata,
    _parse_seqnums,
    _quote_mailbox,
    _require_ok,
    _response_text,
    _serialized,
    _sort_newest_first,
    _with_timeout,
)

logger = logging.getLogger(__name__)

# Bridge disconnects an IDLE after 29 minutes; renew well before
DEFAULT_RENEW_SECONDS = 25 * 60
_IDLE_LIMIT_SECONDS = 29 * 60
BACKOFF_INITIAL = 1.0
BACKOFF_MAX = 300.0
# Event queue per mailbox (the latest new emails)
QUEUE_SIZE = 200
# At most this many new emails are fetched per round; more (e.g. after a long
# outage) only gives the newest in the queue, and the tools then ask Bridge themselves
FETCH_LIMIT = 200
# After a UIDVALIDITY change: emails that arrived this long before the watcher
# was last in step count too (Bridge gets the emails from Proton with a delay)
RECOVER_MARGIN = timedelta(minutes=5)
# At most this many listener rounds may run at the same time; more are skipped
# (a listener that hangs must not be able to fill the memory)
MAX_PENDING_NOTIFICATIONS = 100
# At most this many searches after an IDLE round when Bridge keeps reporting
# new emails in the responses; the rest is caught by the next round
CATCH_UP_ROUNDS = 5

_UIDVALIDITY_RE = re.compile(r"\[UIDVALIDITY\s+(\d+)\]", re.IGNORECASE)
_UIDNEXT_RE = re.compile(r"\[UIDNEXT\s+(\d+)\]", re.IGNORECASE)
_PUSH_RE = re.compile(r"^(?:\*\s+)?\d+\s+(?:EXISTS|RECENT)\b", re.IGNORECASE)
_UID_ITEM_RE = re.compile(r"\bUID\s+(\d+)", re.IGNORECASE)
# Bridge's answer to UID SEARCH UID n:* in a mailbox without emails (instead of OK)
_NO_SUCH_MESSAGE_RE = re.compile(r"\bno such message\b", re.IGNORECASE)
_INTERNALDATE_ITEM_RE = re.compile(r'INTERNALDATE\s+"([^"]*)"', re.IGNORECASE)
_INTERNALDATE_RE = re.compile(
    r"^\s*(\d{1,2})-([A-Za-z]{3})-(\d{4}) (\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})\s*$"
)

Listener = Callable[[str, list[dict[str, Any]]], Awaitable[None]]


def mailbox_key(name: str) -> str:
    """INBOX is compared case-insensitively (RFC 3501), other names exactly."""
    return "INBOX" if name.upper() == "INBOX" else name


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _now() -> str:
    return _utcnow().isoformat(timespec="seconds")


def _imap_date(when: datetime) -> str:
    """A date for SEARCH SINCE (RFC 3501 date), independent of the locale."""
    return f"{when.day:02d}-{_MONTHS[when.month - 1]}-{when.year:04d}"


def _parse_internaldate(text: str) -> datetime | None:
    """INTERNALDATE ("15-Oct-2026 09:00:00 +0200") as UTC, or None."""
    m = _INTERNALDATE_RE.match(text)
    if not m or m.group(2).capitalize() not in _MONTHS:
        return None
    day, mon, year, hh, mm, ss, sign, oh, om = m.groups()
    offset = timedelta(hours=int(oh), minutes=int(om)) * (1 if sign == "+" else -1)
    local = datetime(int(year), _MONTHS.index(mon.capitalize()) + 1, int(day), int(hh), int(mm), int(ss),
                     tzinfo=timezone(offset))
    return local.astimezone(timezone.utc)


@dataclass(frozen=True)
class MailboxInfo:
    uidvalidity: int | None
    uidnext: int | None
    exists: int


def _parse_select(resp) -> MailboxInfo:
    uidvalidity = uidnext = None
    for line in resp.lines:
        if isinstance(line, bytearray):
            continue
        text = _decode(line)
        if m := _UIDVALIDITY_RE.search(text):
            uidvalidity = int(m.group(1))
        if m := _UIDNEXT_RE.search(text):
            uidnext = int(m.group(1))
    return MailboxInfo(uidvalidity=uidvalidity, uidnext=uidnext, exists=_exists(resp) or 0)


def _is_new_mail_push(lines) -> bool:
    return any(_PUSH_RE.match(_decode(line).strip()) for line in lines if not isinstance(line, bytearray))


class _WatchProtocol(_BridgeProtocol):
    """_BridgeProtocol that notices EXISTS/RECENT outside SELECT and IDLE.

    Bridge sends queued updates in the response to the next command (gluon,
    internal/session/handle.go), also UID SEARCH and FETCH. aioimaplib has no
    receiver for them there and drops the line. saw_push is then set, so that
    the watcher searches once more instead of losing the email.
    """

    saw_push = False

    def _untagged_response(self, line: bytes):
        if self.pending_sync_command is None and _PUSH_RE.match(_decode(line).strip()):
            self.saw_push = True
        return super()._untagged_response(line)


def _watch_pushes(client) -> None:
    """Let the watcher's connection use _WatchProtocol (stand-ins are left alone)."""
    protocol = getattr(client, "protocol", None)
    if type(protocol) is _BridgeProtocol:
        protocol.__class__ = _WatchProtocol


async def select_info(imap: IMAPClient, mailbox: str) -> MailboxInfo:
    """SELECT mailbox (with the client's checks) and read UIDVALIDITY/UIDNEXT.

    If UIDNEXT is missing from the response, it is computed from the highest UID.
    """
    info = _parse_select(await imap._select(mailbox))
    if info.uidnext is None:
        highest = 0
        if info.exists:
            resp = await imap._uid("fetch", "*", "(UID)")
            _require_ok(resp, i18n.t('Hämtningen av högsta UID i {mailbox}', mailbox=mailbox))
            uids = [int(m.group(1)) for line in resp.lines if not isinstance(line, bytearray)
                    for m in _UID_ITEM_RE.finditer(_decode(line))]
            highest = max(uids, default=0)
        info = MailboxInfo(info.uidvalidity, highest + 1, info.exists)
    return info


async def new_uids(imap: IMAPClient, after: int) -> list[int]:
    """The UIDs above after in the selected mailbox, ascending.

    Per RFC 3501, "n:*" always gives at least the last email, even when its
    UID is lower than n, so the response is filtered. In an empty mailbox
    Bridge answers "NO no such message" instead of an empty response; that means no emails.
    """
    resp = await imap._client.uid_search("UID", f"{after + 1}:*")
    if resp.result == "NO" and _NO_SUCH_MESSAGE_RE.search(_response_text(resp)):
        return []
    _require_ok(resp, i18n.t('Sökningen efter nya mejl'))
    # aioimaplib removes "* SEARCH": the first line is just the UIDs
    return sorted({u for u in map(int, _parse_seqnums(resp)) if u > after})


async def fetch_metadata(imap: IMAPClient, mailbox: str, uids: list[int]) -> list[dict[str, Any]]:
    """Metadata (like list_emails) for uids in the selected mailbox, newest first.

    BODY.PEEK via _METADATA_ITEMS: nothing is marked as read.
    """
    wanted = {str(u) for u in uids}
    msgs: list[dict[str, Any]] = []
    for start in range(0, len(uids), _FETCH_CHUNK_SIZE):
        chunk = uids[start:start + _FETCH_CHUNK_SIZE]
        resp = await imap._uid("fetch", ",".join(map(str, chunk)), _METADATA_ITEMS)
        _require_ok(resp, i18n.t('Hämtningen av nya mejl i {mailbox}', mailbox=mailbox))
        msgs += [m for m in _parse_fetch_metadata(resp.lines) if m["uid"] in wanted]
    return [{**m, "mailbox": mailbox} for m in _sort_newest_first(msgs)]


async def recover_messages(
    imap: IMAPClient, mailbox: str, cutoff: datetime, known_ids: set[str]
) -> list[dict[str, Any]]:
    """Emails in the selected mailbox that arrived (INTERNALDATE) at cutoff or later, newest first.

    For when UIDVALIDITY has changed and the UIDs cannot be compared. Emails
    whose Message-ID is in known_ids (already reported) are skipped. At most
    FETCH_LIMIT emails; everything is fetched with BODY.PEEK or INTERNALDATE.
    """
    cutoff = cutoff.astimezone(timezone.utc).replace(microsecond=0)
    # SINCE only compares dates (in the server's time zone): take one more day to be safe
    resp = await imap._client.uid_search("SINCE", _imap_date(cutoff - timedelta(days=1)))
    if resp.result == "NO" and _NO_SUCH_MESSAGE_RE.search(_response_text(resp)):
        return []
    _require_ok(resp, i18n.t('Sökningen efter mejl som kom under avbrottet'))
    uids = sorted({int(u) for u in _parse_seqnums(resp)})
    arrived: list[int] = []
    for start in range(0, len(uids), _FETCH_CHUNK_SIZE):
        chunk = uids[start:start + _FETCH_CHUNK_SIZE]
        resp = await imap._uid("fetch", ",".join(map(str, chunk)), "(UID INTERNALDATE)")
        _require_ok(resp, i18n.t('Hämtningen av ankomsttider i {mailbox}', mailbox=mailbox))
        for line in resp.lines:
            if isinstance(line, bytearray):
                continue
            text = _decode(line)
            uid_m, date_m = _UID_ITEM_RE.search(text), _INTERNALDATE_ITEM_RE.search(text)
            when = _parse_internaldate(date_m.group(1)) if date_m else None
            if uid_m and when is not None and when >= cutoff and int(uid_m.group(1)) in uids:
                arrived.append(int(uid_m.group(1)))
    taken = sorted(set(arrived))[-FETCH_LIMIT:]
    msgs = await fetch_metadata(imap, mailbox, taken) if taken else []
    return [m for m in msgs if not (m.get("message_id") and m["message_id"] in known_ids)]


@_serialized
async def poll_new_messages(
    imap: IMAPClient, mailbox: str, after: int | None, uidvalidity: int | None, limit: int
) -> dict[str, Any]:
    """New emails via the tools' shared connection (when the watcher cannot answer).

    after=None, or a UIDVALIDITY other than the given one, gives no emails but a
    new high-water mark (UIDNEXT - 1). Otherwise the oldest `limit` emails above
    after (so that the high-water mark can move forward without gaps), newest first.

    If after lies past the latest email (UIDNEXT - 1), last_uid becomes
    UIDNEXT - 1 and clamped True: a high-water mark must never point past real
    emails.

    Returns a dict with messages, uidvalidity, last_uid (new high-water mark),
    has_more, reset (True if UIDVALIDITY changed) and clamped.
    """
    _quote_mailbox(mailbox)
    await imap._ensure_connected()
    info = await select_info(imap, mailbox)
    newest = info.uidnext - 1
    reset = uidvalidity is not None and info.uidvalidity != uidvalidity
    if after is None or reset or after > newest:
        return {"messages": [], "uidvalidity": info.uidvalidity, "last_uid": newest,
                "has_more": False, "reset": reset, "clamped": after is not None and not reset}
    # An empty mailbox is not searched at all (Bridge answers NO to the search there)
    uids = await new_uids(imap, after) if info.exists else []
    taken = uids[:limit]
    msgs = await fetch_metadata(imap, mailbox, taken) if taken else []
    return {"messages": msgs, "uidvalidity": info.uidvalidity, "last_uid": taken[-1] if taken else after,
            "has_more": len(uids) > len(taken), "reset": False, "clamped": False}


@dataclass
class _MailboxState:
    name: str
    queue_size: int
    events: deque = field(init=False)
    uidvalidity: int | None = None
    # The highest UID the watcher has seen
    watermark: int | None = None
    # The high-water mark when the watcher started (or UIDVALIDITY changed)
    baseline: int | None = None
    # The queue contains every new email with a UID above floor
    floor: int | None = None
    connected: bool = False
    last_event: str | None = None
    last_error: str | None = None
    signal: asyncio.Event = field(default_factory=asyncio.Event)
    # The time the high-water mark was set, and when the watcher last knew it
    # had seen everything (before the latest successful search)
    baseline_at: datetime | None = None
    synced_at: datetime | None = None
    # None until UIDVALIDITY has changed; then the emails that arrived during the outage
    recovered: list[dict[str, Any]] | None = None

    def __post_init__(self) -> None:
        self.events = deque(maxlen=self.queue_size)


class MailWatcher:
    """Watch mailboxes with IDLE on their own connections; see the module documentation."""

    def __init__(
        self,
        settings: Settings,
        *,
        renew_seconds: float = DEFAULT_RENEW_SECONDS,
        backoff_initial: float = BACKOFF_INITIAL,
        backoff_max: float = BACKOFF_MAX,
        queue_size: int = QUEUE_SIZE,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if not 0 < renew_seconds < _IDLE_LIMIT_SECONDS:
            raise ValueError(i18n.t('IDLE måste förnyas inom 29 minuter (Bridge kopplar ner den då)'))
        self._settings = settings
        self.enabled = settings.watch_enabled
        self.mailboxes = settings.watch_mailbox_list
        self._renew = renew_seconds
        self._backoff_initial = backoff_initial
        self._backoff_max = backoff_max
        self._sleep = sleep
        self._states = {mailbox_key(m): _MailboxState(m, queue_size) for m in self.mailboxes}
        self._listeners: list[Listener] = []
        self._tasks: dict[str, asyncio.Task] = {}
        # Listener rounds that are running (references so that they are not garbage-collected)
        self._notify_tasks: set[asyncio.Task] = set()
        self._stopping = False
        # The tools' high-water marks per mailbox: (UIDVALIDITY, UID). Here instead
        # of in the tool module so that they live as long as the session.
        self.marks: dict[str, tuple[int | None, int]] = {}

    # --- Livscykel ------------------------------------------------------------

    def start(self) -> None:
        """Start one background task per mailbox. Does not wait for Bridge."""
        if not self.enabled:
            logger.info("Bevakningen av nya mejl är avstängd (PROTONMAIL_WATCH_ENABLED=false)")
            return
        self._stopping = False
        for key, state in self._states.items():
            if key not in self._tasks:
                self._tasks[key] = asyncio.create_task(
                    self._run(state), name=f"protonmail-watch:{state.name}"
                )

    async def stop(self) -> None:
        """Stop every task (also listeners that are running) and close the connections.

        Can be called several times.
        """
        self._stopping = True
        pending, self._tasks = set(self._tasks.values()), {}
        await _cancel_all(pending)
        # The listeners last: the watcher tasks cannot start new ones now
        await _cancel_all(set(self._notify_tasks))
        self._notify_tasks.clear()
        for state in self._states.values():
            state.connected = False
            self._wake(state)

    # --- Listeners and status ---------------------------------------------------

    def add_listener(self, callback: Listener) -> None:
        """callback(mailbox, messages) is called (awaited) for every round of new emails.

        Each round runs as a task of its own; the watcher does not wait for it
        but restarts IDLE at once. Errors are logged and stop neither the watcher
        nor other listeners. stop() cancels listeners that are still running.
        """
        self._listeners.append(callback)

    def remove_listener(self, callback: Listener) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _state(self, mailbox: str) -> _MailboxState | None:
        return self._states.get(mailbox_key(mailbox))

    def is_watching(self, mailbox: str) -> bool:
        """True if the mailbox is watched and the connection is up right now."""
        state = self._state(mailbox)
        return bool(self.enabled and state is not None and state.connected and not self._stopping)

    def status(self, mailbox: str) -> dict[str, Any]:
        state = self._state(mailbox)
        return {
            "watching": self.is_watching(mailbox),
            "last_event": state.last_event if state else None,
            "last_error": state.last_error if state else None,
        }

    def recent_events(self, mailbox: str) -> list[dict[str, Any]]:
        """The event queue for the mailbox, newest first."""
        state = self._state(mailbox)
        return list(reversed(state.events)) if state else []

    def uidvalidity(self, mailbox: str) -> int | None:
        """The UIDVALIDITY the watcher last saw for the mailbox, or None."""
        state = self._state(mailbox)
        return state.uidvalidity if state else None

    def baseline(self, mailbox: str) -> tuple[int | None, int] | None:
        """(UIDVALIDITY, high-water mark) when watching the mailbox began, or None."""
        state = self._state(mailbox)
        if state is None or state.baseline is None:
            return None
        return state.uidvalidity, state.baseline

    def recovered(self, mailbox: str) -> list[dict[str, Any]] | None:
        """None if UIDVALIDITY has not changed since watching began.

        Otherwise the emails (newest first) that arrived while the watcher was
        down before the latest change. They have UIDs below baseline and so do
        not show in messages_since.
        """
        state = self._state(mailbox)
        return None if state is None or state.recovered is None else list(state.recovered)

    def messages_since(self, mailbox: str, after: int, uidvalidity: int | None) -> list[dict[str, Any]] | None:
        """Emails in the queue with a UID above after, newest first.

        None if the queue cannot answer safely: the mailbox is not watched, after
        is older than the queue or higher than any UID the watcher has seen, or
        UIDVALIDITY is different.
        """
        state = self._state(mailbox)
        if (not self.enabled or state is None or state.floor is None
                or state.uidvalidity != uidvalidity or not state.floor <= after <= state.watermark):
            return None
        return [m for m in reversed(state.events) if int(m["uid"]) > after]

    async def wait_for_messages(
        self, mailbox: str, after: int, uidvalidity: int | None, timeout: float
    ) -> list[dict[str, Any]] | None:
        """Wait until the queue has emails above after, at most timeout seconds.

        An empty list if the time ran out (or the watcher was stopped), None if
        the queue cannot answer (see messages_since). No IMAP commands are sent.
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            msgs = self.messages_since(mailbox, after, uidvalidity)
            if msgs is None or msgs or self._stopping:
                return msgs if msgs is not None else None
            remaining = deadline - loop.time()
            if remaining <= 0:
                return []
            try:
                await _with_timeout(self._state(mailbox).signal.wait(), remaining)
            except asyncio.TimeoutError:
                return self.messages_since(mailbox, after, uidvalidity) or []

    # --- Events -----------------------------------------------------------------

    @staticmethod
    def _wake(state: _MailboxState) -> None:
        signal, state.signal = state.signal, asyncio.Event()
        signal.set()

    def _record(self, state: _MailboxState, msgs: list[dict[str, Any]]) -> None:
        """Put new emails (newest first) in the queue and wake waiting calls."""
        for msg in reversed(msgs):  # oldest first into the queue
            if len(state.events) == state.events.maxlen:
                state.floor = max(state.floor or 0, int(state.events[0]["uid"]))
            state.events.append(msg)
            state.watermark = max(state.watermark or 0, int(msg["uid"]))
        state.last_event = _now()
        self._wake(state)

    def _schedule_notify(self, mailbox: str, msgs: list[dict[str, Any]]) -> None:
        """Call the listeners in a task of their own, without waiting for them."""
        if not self._listeners or self._stopping:
            return
        if len(self._notify_tasks) >= MAX_PENDING_NOTIFICATIONS:
            logger.warning("%d lyssnaromgångar körs redan; notisen om %d mejl i %s hoppas över",
                           len(self._notify_tasks), len(msgs), mailbox)
            return
        task = asyncio.create_task(self._notify(mailbox, msgs), name=f"protonmail-notify:{mailbox}")
        self._notify_tasks.add(task)
        task.add_done_callback(self._notify_done)

    def _notify_done(self, task: asyncio.Task) -> None:
        self._notify_tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.error("Lyssnarna på nya mejl misslyckades: %s", task.exception())

    async def _notify(self, mailbox: str, msgs: list[dict[str, Any]]) -> None:
        for callback in list(self._listeners):
            try:
                await callback(mailbox, msgs)
            except Exception:  # noqa: BLE001 — a listener must not stop the watcher
                logger.exception("En lyssnare på nya mejl i %s misslyckades", mailbox)

    # --- Bevakningsuppgiften --------------------------------------------------

    async def _run(self, state: _MailboxState) -> None:
        delay = self._backoff_initial
        # The last error logged; the same error over and over is only logged the first time
        logged_error: str | None = None
        while not self._stopping:
            imap = IMAPClient(self._settings)
            client = None
            try:
                await imap.connect()
                client = imap._client
                _watch_pushes(client)
                if "IDLE" not in getattr(client.protocol, "capabilities", ()):
                    raise ConnectionError(i18n.t('ProtonMail Bridge stöder inte IDLE'))
                info = await select_info(imap, state.name)
                await self._sync(state, imap, info)
                logger.info("Bevakar %s efter nya mejl (IDLE)", state.name)
                while not self._stopping:
                    await self._idle(imap, client, state)
                    if self._stopping:
                        break
                    await self._catch_up(state, imap, client)
                    # A whole round finished: the next outage is a new error
                    delay, logged_error = self._backoff_initial, None
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 — the watcher must never crash the server
                error = str(exc) or type(exc).__name__
                # The same error over and over (Bridge down) is only logged the first time
                log = logger.warning if error != logged_error else logger.debug
                state.last_error = logged_error = error
                log("Bevakningen av %s avbröts: %s — nytt försök om %g s", state.name, error, delay)
            finally:
                state.connected = False
                _shutdown(imap, client)
            if self._stopping:
                break
            await self._sleep(delay)
            delay = min(delay * 2, self._backoff_max)

    async def _sync(self, state: _MailboxState, imap: IMAPClient, info: MailboxInfo) -> None:
        """After (re)connecting: set the high-water mark or fetch what has arrived."""
        now = _utcnow()
        if state.uidvalidity is not None and info.uidvalidity != state.uidvalidity:
            logger.warning(
                "UIDVALIDITY för %s ändrades (%s → %s): de gamla UID:na gäller inte, "
                "vattenmärket nollställs", state.name, state.uidvalidity, info.uidvalidity,
            )
            await self._reset(state, imap, info, now)
            return
        state.uidvalidity = info.uidvalidity
        if state.watermark is None:
            state.watermark = state.baseline = state.floor = info.uidnext - 1
            state.baseline_at = state.synced_at = now
        elif info.exists:  # an empty mailbox has nothing new (and Bridge answers NO to the search)
            await self._fetch_new(state, imap)
        else:
            state.synced_at = now

    async def _reset(self, state: _MailboxState, imap: IMAPClient, info: MailboxInfo, now: datetime) -> None:
        """New UIDVALIDITY: a new baseline, and look up the emails from the outage by arrival time."""
        known = {m["message_id"] for m in state.events if m.get("message_id")}
        cutoff = None
        if state.synced_at is not None:
            cutoff = max(state.synced_at - RECOVER_MARGIN, state.baseline_at or state.synced_at)
        state.events.clear()
        self.marks.pop(mailbox_key(state.name), None)
        state.uidvalidity = info.uidvalidity
        state.watermark = state.baseline = state.floor = info.uidnext - 1
        state.baseline_at = state.synced_at = now
        state.recovered = []
        if cutoff is not None and info.exists:
            try:
                state.recovered = await recover_messages(imap, state.name, cutoff, known)
            except (asyncio.CancelledError, ConnectionError, asyncio.TimeoutError):
                raise
            except Exception as exc:  # noqa: BLE001 — the note points to list_emails anyway
                logger.warning("Mejlen från avbrottet i %s kunde inte letas fram: %s", state.name, exc)
        self._wake(state)  # waiting calls see that UIDVALIDITY has changed
        if state.recovered:
            state.last_event = _now()
            logger.info("%d mejl i %s kom medan bevakningen var nere", len(state.recovered), state.name)
            self._schedule_notify(state.name, state.recovered)

    async def _catch_up(self, state: _MailboxState, imap: IMAPClient, client) -> None:
        """Fetch new emails after an IDLE round, until nothing suggests more.

        Done after every round, also the renewal: an EXISTS between DONE and OK
        is in the IDLE queue and never comes again. If Bridge reports a new email
        in the response to the search or the fetch (saw_push), it searches again,
        at most CATCH_UP_ROUNDS times.
        """
        protocol = getattr(client, "protocol", None)
        for _ in range(CATCH_UP_ROUNDS):
            if protocol is not None:
                protocol.saw_push = False
            _drain(client)  # covered by the search below
            await self._fetch_new(state, imap)
            if not (getattr(protocol, "saw_push", False) is True or _drain(client)):
                return

    async def _fetch_new(self, state: _MailboxState, imap: IMAPClient) -> None:
        checked = _utcnow()
        uids = await new_uids(imap, state.watermark)
        if not uids:
            state.synced_at = checked
            return
        if len(uids) > FETCH_LIMIT:
            uids = uids[-FETCH_LIMIT:]
            state.floor = max(state.floor or 0, uids[0] - 1)
        msgs = await fetch_metadata(imap, state.name, uids)
        state.watermark = uids[-1]
        state.synced_at = checked
        self._record(state, msgs)
        logger.info("%d nytt/nya mejl i %s", len(msgs), state.name)
        self._schedule_notify(state.name, msgs)

    async def _idle(self, imap: IMAPClient, client, state: _MailboxState | None = None) -> bool:
        """One IDLE round. True on a new email, False when it is time to renew.

        Once Bridge has confirmed IDLE, state counts as connected. Raises if the
        connection breaks, Bridge refuses IDLE or does not answer.
        """
        if self._stopping:
            return False
        if _drain(client):
            return True  # an email nobody has fetched yet: search before IDLE
        try:
            idle = await _with_timeout(client.idle_start(timeout=self._renew), imap.timeout)
        except asyncio.TimeoutError:
            raise asyncio.TimeoutError(
                i18n.t('ProtonMail Bridge bekräftade inte IDLE inom {timeout:g} s', timeout=imap.timeout)
            ) from None
        except Abort:
            raise ConnectionError("ProtonMail Bridge nekade IDLE") from None
        if state is not None:
            state.connected, state.last_error = True, None
        new_mail = False
        push = None
        try:
            while True:
                push = asyncio.ensure_future(client.wait_server_push(timeout=self._renew + imap.timeout))
                done, _ = await asyncio.wait({push, idle}, return_when=asyncio.FIRST_COMPLETED)
                if push not in done:
                    idle.result()  # ConnectionError if the connection broke
                    raise ConnectionError("ProtonMail Bridge avslutade IDLE")
                lines = push.result()
                if lines == STOP_WAIT_SERVER_PUSH:
                    break  # time to renew
                if _is_new_mail_push(lines):
                    new_mail = True
                    break
        finally:
            if push is not None and not push.done():
                push.cancel()
        if client.has_pending_idle():
            client.idle_done()
            try:
                await _with_timeout(idle, imap.timeout)
            except asyncio.TimeoutError:
                raise asyncio.TimeoutError(
                    i18n.t('ProtonMail Bridge avslutade inte IDLE inom {timeout:g} s', timeout=imap.timeout)
                ) from None
        return new_mail


async def _cancel_all(pending: set[asyncio.Task]) -> None:
    """Cancel the tasks and wait until they are really finished.

    A task that swallows a cancellation (e.g. a listener that catches
    CancelledError) would otherwise carry on and make stop() hang: so cancel
    again until it is done.
    """
    while pending:
        for task in pending:
            task.cancel()
        done, pending = await asyncio.wait(pending, timeout=0.5)
        for task in done:
            if not task.cancelled() and task.exception() is not None:
                logger.warning("Bevakningen avslutades med fel: %s", task.exception())


def _drain(client) -> bool:
    """Drain the IDLE queue (e.g. a delayed renewal signal). True if it had EXISTS/RECENT."""
    queue = client.protocol.idle_queue
    pushed = False
    while not queue.empty():
        lines = queue.get_nowait()
        if lines != STOP_WAIT_SERVER_PUSH and _is_new_mail_push(lines):
            pushed = True
    return pushed


def _shutdown(imap: IMAPClient, client) -> None:
    """Close the connection and aioimaplib's own tasks (no loose tasks)."""
    if client is not None:
        waiter = getattr(client, "_idle_waiter", None)
        if waiter is not None:
            waiter.cancel()
        for task in list(getattr(client, "tasks", ())):
            task.cancel()
        _close_transport(client)
    imap._discard_connection()
