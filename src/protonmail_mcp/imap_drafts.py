"""Drafts in Drafts via IMAP APPEND.

Bridge turns an APPEND to Drafts into a real draft in Proton, which is visible
and can be edited and sent in Proton's apps. EXPUNGE in Drafts deletes
permanently; that is why a replaced draft is moved to Trash instead. The
functions here take the IMAPClient as their first argument and run under the
client's lock (``_serialized``), like the methods in IMAPClient.
"""
from __future__ import annotations

import asyncio
import re

import aioimaplib

from . import i18n
from . import policy

from .imap_client import (
    IMAPClient,
    _UID_RE,
    _decode,
    _imap_quoted,
    _quote_mailbox,
    _require_ok,
    _serialized,
    _validate_uid,
    _with_timeout,
)

DRAFTS = "Drafts"
TRASH = "Trash"
# Bridge always sets \Seen on drafts; \Draft makes it a draft
_DRAFT_FLAGS = r"(\Draft \Seen)"
# Response code from UIDPLUS (RFC 4315): [APPENDUID <uidvalidity> <uid>]
_APPENDUID_RE = re.compile(r"\[APPENDUID\s+\d+\s+(\d+)\]", re.IGNORECASE)


async def _append(imap: IMAPClient, message: bytes):
    """APPEND to Drafts with a timeout (aioimaplib has none of its own for APPEND)."""
    try:
        return await _with_timeout(
            imap._client.append(message, mailbox=_quote_mailbox(DRAFTS), flags=_DRAFT_FLAGS),
            imap.uid_timeout,
        )
    except asyncio.TimeoutError:
        raise asyncio.TimeoutError(
            i18n.t('ProtonMail Bridge svarade inte på APPEND till {DRAFTS} inom {uid_timeout:g} s', DRAFTS=DRAFTS, uid_timeout=imap.uid_timeout)
        ) from None


def _appenduid(resp) -> str | None:
    for line in resp.lines:
        m = _APPENDUID_RE.search(_decode(line))
        if m:
            return m.group(1)
    return None


async def _find_by_message_id(imap: IMAPClient, message_id: str) -> str | None:
    """The UID of the draft with this Message-ID in Drafts (the newest if several).

    Only used when Bridge does not answer with APPENDUID. The draft is then
    already saved, so an error here gives None instead of an error — otherwise
    the caller could believe nothing was saved and create another one.
    """
    try:
        criteria = ["HEADER", "Message-ID", _imap_quoted(message_id, "Message-ID")]
        await imap._select(DRAFTS)
        seqnums = await imap._search_seqnums(criteria)
        if not seqnums:
            return None
        resp = await imap._client.fetch(",".join(seqnums), "(UID)")
    except ValueError:
        return None
    if resp.result != "OK":
        return None
    uids = [int(m.group(1)) for line in resp.lines if (m := _UID_RE.search(_decode(line)))]
    return str(max(uids)) if uids else None


async def _store_draft(imap: IMAPClient, message: bytes, message_id: str | None) -> str | None:
    resp = await _append(imap, message)
    _require_ok(resp, i18n.t('Sparandet av utkastet i {DRAFTS}', DRAFTS=DRAFTS))
    uid = _appenduid(resp)
    if uid is None and message_id:
        uid = await _find_by_message_id(imap, message_id)
    return uid


@_serialized
@policy.write_operation("append_draft", draft=True, mailbox=DRAFTS)
async def append_draft(imap: IMAPClient, message: bytes, message_id: str | None) -> str | None:
    """Put a finished message in Drafts as a draft (the flags \\Draft \\Seen).

    Returns the draft's UID in Drafts: from APPENDUID if Bridge answers with
    it, otherwise by searching for the Message-ID. None if the UID could not be
    found (the draft is saved anyway). Raises ValueError if Bridge refuses to save.
    """
    await imap._ensure_connected()
    return await _store_draft(imap, message, message_id)


async def _move_to_trash(imap: IMAPClient, uid: str) -> None:
    """Move a draft from Drafts to Trash (UID MOVE on exactly that UID).

    Bridge then moves the draft to the trash in Proton, where it can be
    restored. The lock is already held here, so the client's undecorated _move is used.
    """
    await imap._move(DRAFTS, uid, TRASH)


def _new_draft_saved(new_uid: str | None, message_id: str | None) -> str:
    unknown = i18n.t("okänt")
    return i18n.t(
        "Det nya utkastet sparades i {DRAFTS} (UID {uid}, Message-ID {message_id})",
        DRAFTS=DRAFTS,
        uid=new_uid or unknown,
        message_id=message_id or unknown,
    )


_RETRY_WARNING = "Kör inte update_draft igen — då blir det ett utkast till."


@_serialized
@policy.write_operation("replace_draft", draft=True, destructive=True, mailbox=DRAFTS)
async def replace_draft(
    imap: IMAPClient, old_uid: str, message: bytes, message_id: str | None
) -> str | None:
    """Replace the draft old_uid in Drafts with a new message.

    The order means nothing is lost: first the old draft is checked to exist,
    then the new one is saved with APPEND, and only when that has succeeded is
    the old one moved to Trash (not permanently deleted — it can be restored
    from there). If APPEND fails, the old one is not touched. If the move fails
    or is interrupted (timeout, broken connection), ValueError is raised with
    the new draft's UID and Message-ID, so that no one believes nothing was
    saved. Returns the new draft's UID (None if Bridge did not give it).
    """
    safe_uid = _validate_uid(old_uid)
    await imap._ensure_connected()
    await imap._select(DRAFTS)
    await imap._require_uid(DRAFTS, safe_uid)
    new_uid = await _store_draft(imap, message, message_id)
    try:
        await _move_to_trash(imap, safe_uid)
    except ValueError as exc:
        raise ValueError(
            i18n.t(
                '{new_draft_saved}, men det gamla (UID {safe_uid}) kunde inte flyttas till {TRASH}, så '
                'båda finns kvar i {DRAFTS}: {exc}. {RETRY_WARNING}',
                new_draft_saved=_new_draft_saved(new_uid, message_id),
                safe_uid=safe_uid,
                TRASH=TRASH,
                DRAFTS=DRAFTS,
                exc=exc,
                RETRY_WARNING=i18n.t(_RETRY_WARNING),
            )
        ) from exc
    except (asyncio.TimeoutError, OSError, aioimaplib.AioImapException) as exc:
        # The new draft already exists: an error that looks like "nothing happened"
        # makes Claude run update_draft again and create a third. After the
        # interruption the protocol state is unknown, so the connection is released
        # here (_serialized only does that for these exception types).
        imap._discard_connection()
        detail = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
        raise ValueError(
            i18n.t(
                '{new_draft_saved}, men flytten av det gamla (UID {safe_uid}) till {TRASH} avbröts '
                '({detail}). Det gamla kan ligga kvar i {DRAFTS} eller redan i {TRASH} — kontrollera '
                'med list_emails(mailbox="{DRAFTS}"). {RETRY_WARNING}',
                new_draft_saved=_new_draft_saved(new_uid, message_id),
                safe_uid=safe_uid,
                TRASH=TRASH,
                detail=detail,
                DRAFTS=DRAFTS,
                RETRY_WARNING=i18n.t(_RETRY_WARNING),
            )
        ) from exc
    return new_uid


async def _has_uid(imap: IMAPClient, uid: str) -> bool:
    """Does the UID exist in the selected mailbox? (Bridge answers OK without data if not.)"""
    resp = await imap._uid("fetch", uid, "(UID)")
    _require_ok(resp, i18n.t('Kontrollen av UID {uid} i {DRAFTS}', uid=uid, DRAFTS=DRAFTS))
    return any(
        (m := _UID_RE.search(_decode(line))) and int(m.group(1)) == int(uid)
        for line in resp.lines
    )


async def _expunge_draft(imap: IMAPClient, uid: str) -> None:
    """UID STORE \\Deleted + UID EXPUNGE on the draft in Drafts (which is selected).

    Does not wait as delete_email does when Bridge refuses with Code=2501: after
    a send Bridge has often already removed the draft in Proton, and
    remove_sent_draft checks itself whether it is still there.
    """
    resp = await imap._uid("store", uid, "+FLAGS", r"(\Deleted)")
    _require_ok(resp, i18n.t('Borttagningsmarkeringen av UID {uid} i {DRAFTS}', uid=uid, DRAFTS=DRAFTS))
    resp = await imap._uid("expunge", uid)
    if resp.result != "OK":
        # Do not leave \Deleted behind: the next EXPUNGE in the mailbox would otherwise take it
        await imap._uid("store", uid, "-FLAGS", r"(\Deleted)")
    _require_ok(resp, i18n.t('Den permanenta raderingen av UID {uid} i {DRAFTS}', uid=uid, DRAFTS=DRAFTS))


@_serialized
@policy.write_operation("remove_sent_draft", mailbox=DRAFTS)
async def remove_sent_draft(imap: IMAPClient, uid: str) -> bool:
    """Remove a draft from Drafts after it has been sent.

    Bridge itself removes a draft that the sent message refers to
    (<id@protonmail.internalid> in References, which Bridge adds when the draft
    is fetched; internal/services/smtp/smtp.go, getParentID). Therefore: if the
    UID no longer exists the draft counts as removed; if it exists it is deleted
    permanently (UID STORE \\Deleted + UID EXPUNGE on exactly that UID). If the
    deletion is refused it is checked again — if Bridge has removed it in the
    meantime, that is not an error.

    Returns True if the draft was deleted here, False if it was already gone.
    Raises ValueError if it could not be deleted and is still there.
    """
    safe_uid = _validate_uid(uid)
    await imap._ensure_connected()
    await imap._select(DRAFTS)
    if not await _has_uid(imap, safe_uid):
        return False
    try:
        await _expunge_draft(imap, safe_uid)
    except ValueError:
        await imap._select(DRAFTS)
        if not await _has_uid(imap, safe_uid):
            return False
        raise
    return True
