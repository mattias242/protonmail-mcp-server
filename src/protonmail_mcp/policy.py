"""Limits on what the server (and so an LLM) may do with the account.

The settings (PROTONMAIL_READ_ONLY and others, see config.py) are checked
centrally, so that no tool can forget them:

- The IMAPClient methods and module functions that write (flags, moves,
  deletion, labels, folders, drafts) are decorated with ``write_operation``,
  which refuses before Bridge is contacted.
- SMTPClient checks the send policy in the shared delivery path.
- The MCP server (server.py) also refuses tools by name before they run,
  so that a tool that first reads the original (e.g. reply_to_email) does not
  even read when the send would be refused anyway.

Every refusal is a ValueError with a text that reaches the client unchanged.
"""
from __future__ import annotations

import functools
import inspect
import math
import time
from collections import deque
from datetime import datetime, timedelta
from typing import Any, Callable

from . import i18n
from . import audit
from .config import normalize_domain, parse_allowed_recipients

# The tools per category. Used by the MCP server to refuse early; the real
# block is in the clients. A tool missing here is let through to the clients'
# blocks (tests/unit/test_llm_skick_skrivskydd.py requires every registered
# tool to be in its list there).
WRITE_TOOLS = frozenset({
    "mark_email_read",
    "mark_email_unread",
    "move_email",
    "delete_email",
    "create_folder",
    "delete_folder",
    "rename_folder",
    "add_label",
    "remove_label",
    "flag_email",
    "unflag_email",
})
DRAFT_TOOLS = frozenset({
    "create_draft",
    "create_reply_draft",
    "create_forward_draft",
    "update_draft",
})
SEND_TOOLS = frozenset({
    "send_email",
    "reply_to_email",
    "forward_email",
    "send_draft",
})
# Tools that move, delete, rename or replace something: all with
# destructiveHint except the sends, which PROTONMAIL_SEND_MODE governs. Refused
# with PROTONMAIL_ALLOW_DESTRUCTIVE=false (tests/unit/test_llm_skick_destruktivt.py
# requires the list to match the tools' classification).
DESTRUCTIVE_TOOLS = frozenset({
    "move_email",
    "delete_email",
    "delete_folder",
    "rename_folder",
    "remove_label",
    "update_draft",
})


def _read_only(settings: Any) -> bool:
    # "is True": a stand-in (MagicMock) as settings must not count as switched on
    return getattr(settings, "read_only", False) is True


def require_write(settings: Any, action: str) -> None:
    """ValueError if the account is read-only (PROTONMAIL_READ_ONLY=true)."""
    if _read_only(settings):
        raise ValueError(
            i18n.t(
                'Kontot är skrivskyddat för den här servern (PROTONMAIL_READ_ONLY=true), så {action} '
                'vägras. Inget har ändrats eller skickats.',
                action=action,
            )
        )


_DRAFT_HINT = (
    "Skapa ett utkast i stället med create_draft, create_reply_draft eller "
    "create_forward_draft, så kan användaren granska och skicka det själv i Proton."
)


def _send_mode(settings: Any) -> str:
    mode = getattr(settings, "send_mode", "send")
    return mode if mode in ("send", "draft_only", "disabled") else "send"


def require_send(settings: Any, action: str) -> None:
    """ValueError if sending is not allowed (read-only or PROTONMAIL_SEND_MODE)."""
    require_write(settings, action)
    mode = _send_mode(settings)
    if mode == "draft_only":
        raise ValueError(
            i18n.t(
                'Servern får inte skicka e-post (PROTONMAIL_SEND_MODE=draft_only), så {action} vägras '
                'och inget skickades. {DRAFT_HINT}',
                action=action,
                DRAFT_HINT=i18n.t(_DRAFT_HINT),
            )
        )
    if mode == "disabled":
        raise ValueError(
            i18n.t(
                'Servern får varken skicka e-post eller skapa utkast (PROTONMAIL_SEND_MODE=disabled), '
                'så {action} vägras och inget skickades.',
                action=action,
            )
        )


def require_draft(settings: Any, action: str) -> None:
    """ValueError if drafts may not be created or changed (read-only or disabled)."""
    require_write(settings, action)
    if _send_mode(settings) == "disabled":
        raise ValueError(
            i18n.t(
                'Servern får varken skicka e-post eller skapa utkast (PROTONMAIL_SEND_MODE=disabled), '
                'så {action} vägras. Inget har sparats.',
                action=action,
            )
        )


def _allow_destructive(settings: Any) -> bool:
    # "is False": a stand-in (MagicMock) as settings must not count as switched off
    return getattr(settings, "allow_destructive", True) is not False


def _refuse_destructive(settings: Any, action: str) -> None:
    """ValueError with PROTONMAIL_ALLOW_DESTRUCTIVE=false (read-only is checked separately)."""
    if not _allow_destructive(settings):
        raise ValueError(
            i18n.t(
                'Servern får inte flytta, radera, byta namn på eller ersätta något i kontot '
                '(PROTONMAIL_ALLOW_DESTRUCTIVE=false), så {action} vägras. Inget har ändrats. Läsa, '
                'markera, stjärnmärka, lägga till etiketter och skapa nya utkast (create_draft, '
                'create_reply_draft, create_forward_draft) går bra; be användaren göra ändringen själv '
                'i Proton.',
                action=action,
            )
        )


def hidden_tools(settings: Any) -> frozenset[str]:
    """The tools left out of tools/list for the model with these settings.

    They are also refused by name (check_tool) if a client calls them anyway.
    ``None`` (the settings could not be read) hides them — fail-closed.
    From pull request #6 by Mitch Lindgren.
    """
    if settings is None or not _allow_destructive(settings):
        return DESTRUCTIVE_TOOLS
    return frozenset()


def check_tool(settings: Any, tool: str) -> None:
    """Refuse a tool by name, before it runs (called by the MCP server)."""
    if tool in SEND_TOOLS:
        require_send(settings, tool)
    elif tool in DRAFT_TOOLS:
        require_draft(settings, tool)
    elif tool in WRITE_TOOLS:
        require_write(settings, tool)
    if tool in DESTRUCTIVE_TOOLS:
        _refuse_destructive(settings, tool)


def _is_allowed(address: str, rules: tuple[tuple[str, str], ...]) -> bool:
    local, _, domain = address.rpartition("@")
    normalized = normalize_domain(domain)
    if not local or normalized is None:
        return False
    return ("", normalized) in rules or (local, normalized) in rules


def check_recipients(settings: Any, recipients: list[str]) -> None:
    """ValueError if any recipient is not allowed. Nothing is sent then."""
    raw = getattr(settings, "allowed_recipients", "")
    rules = parse_allowed_recipients(raw) if isinstance(raw, str) else ()
    if not rules:
        return
    refused: list[str] = []
    for address in recipients:
        if not _is_allowed(address, rules) and address not in refused:
            refused.append(address)
    if refused:
        raise ValueError(
            i18n.t(
                'Skicket vägrades: {join} finns inte bland de tillåtna mottagarna '
                '(PROTONMAIL_ALLOWED_RECIPIENTS). Inget mejl skickades till någon.',
                join=', '.join(refused),
            )
        )


def _limit(settings: Any, name: str) -> int:
    value = getattr(settings, name, 0)
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def check_recipient_count(settings: Any, recipients: list[str]) -> None:
    """ValueError if the send has more unique recipients than PROTONMAIL_MAX_RECIPIENTS."""
    limit = _limit(settings, "max_recipients")
    count = len({address.lower() for address in recipients})
    if limit and count > limit:
        raise ValueError(
            i18n.t(
                'Skicket vägrades: {count} mottagare, men högst {limit} per mejl är tillåtet '
                '(PROTONMAIL_MAX_RECIPIENTS). Inget mejl skickades.',
                count=count,
                limit=limit,
            )
        )


_WINDOW = 3600.0


def _wait_text(seconds: float) -> str:
    if seconds >= 60:
        minutes = math.ceil(seconds / 60)
        if minutes == 1:
            return i18n.t("om {minutes} minut", minutes=minutes)
        return i18n.t("om {minutes} minuter", minutes=minutes)
    whole = max(1, math.ceil(seconds))
    if whole == 1:
        return i18n.t("om {whole} sekund", whole=whole)
    return i18n.t("om {whole} sekunder", whole=whole)


class SendRateLimiter:
    """At most PROTONMAIL_MAX_SENDS_PER_HOUR sends in a sliding hour.

    The counter lives in memory. ``acquire`` checks and counts the send in
    one sweep (with no await in between, so concurrent calls cannot slip past).
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._times: deque[float] = deque()

    def acquire(self, settings: Any) -> None:
        limit = _limit(settings, "max_sends_per_hour")
        if not limit:
            return
        now = self._clock()
        while self._times and now - self._times[0] >= _WINDOW:
            self._times.popleft()
        if len(self._times) >= limit:
            wait = self._times[-limit] + _WINDOW - now
            at = (datetime.now() + timedelta(seconds=wait)).strftime("%H:%M:%S")
            raise ValueError(
                i18n.t(
                    'Skicket vägrades: högst {limit} skick per timme är tillåtet '
                    '(PROTONMAIL_MAX_SENDS_PER_HOUR), och gränsen är nådd. Nästa skick går {wait_text} '
                    '(kl. {at}). Inget mejl skickades.',
                    limit=limit,
                    wait_text=_wait_text(wait),
                    at=at,
                )
            )
        self._times.append(now)


# Arguments that may end up in the audit log, and the field they are written to.
# Everything else (e.g. the message in a draft) is left out.
_AUDIT_ARGS = {
    "mailbox": "mailbox",
    "name": "mailbox",
    "old_name": "mailbox",
    "target": "target",
    "new_name": "target",
    "label": "label",
    "uid": "uids",
    "old_uid": "uids",
    "uids": "uids",
    "permanent": "permanent",
    "force": "force",
    "flags": "flags",
    "add": "add",
    "starred": "starred",
    "message_id": "message_id",
}


def _audit_fields(bound: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for arg, value in bound.items():
        key = _AUDIT_ARGS.get(arg)
        if key is None or value is None:
            continue
        if key == "uids":
            value = [str(v) for v in value] if isinstance(value, (list, tuple)) else [str(value)]
        elif not isinstance(value, (str, bool, int)):
            value = str(value)
        fields[key] = value
    return fields


def _result_fields(value: Any) -> tuple[str, dict[str, Any]]:
    """("ok"/"error", extra fields) from the write function's return value."""
    if isinstance(value, dict) and "ok" in value and "failed" in value:
        failed = [str(f.get("uid")) for f in value["failed"] if isinstance(f, dict)]
        return ("error" if failed else "ok"), {"ok_uids": list(value["ok"]), "failed_uids": failed}
    if isinstance(value, str):
        return "ok", {"new_uid": value}
    return "ok", {}


def write_operation(
    action: str, *, draft: bool = False, destructive: bool = False, mailbox: str | None = None
):
    """Decorator for IMAP functions that write to the account.

    The decorated function's first argument is the IMAPClient (``self`` or
    ``imap``); the policy is read from its ``_settings``. The check is made
    before the function runs, so before anything is validated or sent to Bridge.
    Every call, also a refused one, gives a line in the audit log (audit.py)
    with action, mailbox, UIDs and result — never message content.
    ``draft=True`` for drafts (the send mode applies), ``destructive=True`` for
    what moves, deletes, renames or replaces something
    (PROTONMAIL_ALLOW_DESTRUCTIVE applies).
    ``mailbox`` gives the mailbox for functions that do not take it as an argument.
    Put the decorator closest to the function (under ``_serialized``), so that
    calls via ``__wrapped__`` (without the lock) are checked too.
    """
    base = require_draft if draft else require_write

    def check(settings: Any, action: str) -> None:
        base(settings, action)
        if destructive:
            _refuse_destructive(settings, action)

    def decorate(func):
        signature = inspect.signature(func)

        @functools.wraps(func)
        async def wrapper(imap, *args, **kwargs):
            settings = getattr(imap, "_settings", None)
            try:
                bound = signature.bind(imap, *args, **kwargs).arguments
            except TypeError:
                bound = {}
            fields = _audit_fields(bound)
            if mailbox is not None:
                fields.setdefault("mailbox", mailbox)
            try:
                check(settings, action)
                value = await func(imap, *args, **kwargs)
            except BaseException as exc:
                audit.record(settings, action, result="error", error=exc, **fields)
                raise
            result, extra = _result_fields(value)
            audit.record(settings, action, result=result, **fields, **extra)
            return value
        return wrapper
    return decorate
