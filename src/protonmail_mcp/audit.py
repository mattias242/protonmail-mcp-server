"""Audit log: one JSON line for every send and every writing IMAP operation.

The line has the time (UTC), the tool (if the call came from an MCP tool), the
action, mailbox, UIDs, recipient addresses, Message-ID and result ("ok"/"error",
with the error). It NEVER contains subject, body, attachments or password: only
the fields passed explicitly to ``record`` are written.

The line is always logged at INFO to the logger ``protonmail_mcp.audit`` (stderr),
but there with the recipient addresses replaced by a count and addresses in the
error text masked: stderr is often kept in the client's log file, and Bcc must
stay secret. The complete line goes to the file PROTONMAIL_AUDIT_LOG if it is
set. The file is created with mode 0600 and never opened through a symlink. If
the file cannot be written, a warning is logged; the operation is not affected.
"""
from __future__ import annotations

import json
import logging
import os
import re
import stat
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("protonmail_mcp.audit")
logger.setLevel(logging.INFO)

# The name of the MCP tool running right now (set by the server around every call)
current_tool: ContextVar[str | None] = ContextVar("protonmail_mcp_current_tool", default=None)

_MAX_ERROR_CHARS = 500

# Addresses in error texts on stderr (e.g. "secret@y.se is not allowed"):
# a quoted local part ("secret,bcc"@evil.com, also with \" inside) or a
# word with @. The word is only matched from its start (the lookbehind), so
# that a long word without @ is read once and not once per character.
_DELIMS = r"\s<>\"',;:()\[\]"
_EMAIL_RE = re.compile(
    rf'"(?:[^"\\\r\n]|\\.)*"@[^{_DELIMS}]+'
    rf"|(?<![^{_DELIMS}])[^{_DELIMS}]+@[^{_DELIMS}]+"
)
_MASK = "<adress>"

_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)


def _full_error_text(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}" if str(error) else type(error).__name__


def _clip(text: str) -> str:
    return text if len(text) <= _MAX_ERROR_CHARS else text[:_MAX_ERROR_CHARS] + " …"


def _error_text(error: BaseException) -> str:
    return _clip(_full_error_text(error))


def record(
    settings: Any,
    action: str,
    *,
    result: str,
    error: BaseException | None = None,
    **fields: Any,
) -> None:
    """Write an audit line. Fields whose value is None are left out. Never raises."""
    entry: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": current_tool.get(),
        "action": action,
    }
    entry.update({key: value for key, value in fields.items() if value is not None})
    entry["result"] = result
    full_error = _full_error_text(error) if error is not None else None
    if full_error is not None:
        entry["error"] = _clip(full_error)
    try:
        line = json.dumps(entry, ensure_ascii=False, default=str)
        stderr_line = json.dumps(_redacted(entry, full_error), ensure_ascii=False, default=str)
    except (TypeError, ValueError) as exc:  # should not happen; the operation must not be stopped
        logger.warning("Kunde inte skapa granskningsraden för %s: %s", action, exc)
        return
    logger.info("%s", stderr_line)
    path = getattr(settings, "audit_log", None)
    if isinstance(path, Path):
        _append(path, line)


def _address_forms(address: str) -> set[str]:
    """The forms a known recipient can take in an error text: as it is, with
    the local part unquoted, and with the domain in Unicode instead of punycode."""
    local, _, domain = address.rpartition("@")
    locals_ = {local}
    if len(local) >= 2 and local.startswith('"') and local.endswith('"'):
        locals_.add(re.sub(r"\\(.)", r"\1", local[1:-1]))
    domains = {domain}
    try:
        domains.add(domain.encode("ascii").decode("idna"))
    except UnicodeError:
        pass
    return {f"{lp}@{d}" for lp in locals_ for d in domains if lp and d}


def mask_addresses(text: str, recipients: Any = ()) -> str:
    """The error text with the addresses masked as <adress>.

    First exactly the known recipients are replaced (every form, ignoring
    case), then everything that looks like an address, also with a quoted
    local part. The caller truncates the text afterwards, so that truncation
    never leaves half an address unmasked.
    """
    known: set[str] = set()
    if isinstance(recipients, (list, tuple, set)):
        for address in recipients:
            if isinstance(address, str) and "@" in address:
                known |= _address_forms(address)
    if known:
        pattern = "|".join(re.escape(a) for a in sorted(known, key=len, reverse=True))
        text = re.sub(pattern, _MASK, text, flags=re.IGNORECASE)
    return _EMAIL_RE.sub(_MASK, text)


def _redacted(entry: dict[str, Any], full_error: str | None = None) -> dict[str, Any]:
    """The line for stderr: a count of recipients instead of addresses, masked error text.

    The error text is masked at its full length and truncated last.
    """
    redacted = dict(entry)
    recipients = entry.get("recipients", ())
    if "recipients" in redacted:
        redacted["recipients"] = {"count": len(redacted["recipients"])}
    if "error" in redacted:
        source = full_error if full_error is not None else redacted["error"]
        redacted["error"] = _clip(mask_addresses(source, recipients))
    return redacted


def _append(path: Path, line: str) -> None:
    """Append the line to the file: created 0600, never through a symlink or hard link."""
    try:
        if not _O_NOFOLLOW and path.is_symlink():  # platform without O_NOFOLLOW
            raise OSError("sökvägen är en symlänk")
        fd = os.open(
            path,
            os.O_WRONLY | os.O_APPEND | os.O_CREAT | _O_NOFOLLOW | _O_NONBLOCK | _O_CLOEXEC,
            0o600,
        )
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise OSError("inte en vanlig fil")
            if st.st_nlink != 1:
                raise OSError("filen har flera hårda länkar")
            if stat.S_IMODE(st.st_mode) & 0o077:
                os.fchmod(fd, 0o600)
            os.write(fd, (line + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except OSError as exc:
        logger.warning("Kunde inte skriva granskningsloggen %s: %s", path, exc)
