"""Shared code for IMAP operations on several UIDs in the same mailbox.

The result has the form {"ok": [uid, ...], "failed": [{"uid": ..., "error": ...}]},
with the UIDs in the order they were given. Format errors (invalid UID, too many
UIDs) give a ValueError for the whole call before Bridge is contacted; errors that
concern a single email (does not exist, Bridge refuses) end up in "failed".
"""
import asyncio
import logging
import re
import time
from typing import Any

import aioimaplib

from . import i18n
from . import policy

from .imap_client import (
    _READD_DELETES,
    _UID_RE,
    IMAPClient,
    _check_move,
    _decode,
    _mailbox_key,
    _quote_mailbox,
    _require_ok,
    _response_text,
    _serialized,
    _validate_uid,
)

logger = logging.getLogger(__name__)

MAX_UIDS = 100

# Errors that a "best effort" step catches: Bridge refuses (ValueError), timeout
# (TimeoutError is an OSError), broken connection and aioimaplib's own errors.
# Everything except ValueError leaves the protocol in an unknown state: discard the connection.
BEST_EFFORT_ERRORS = (ValueError, OSError, aioimaplib.AioImapException)


def drop_connection_after(imap: IMAPClient, exc: BaseException) -> str:
    """Discard the connection after an error that is not a ValueError; return the error as text."""
    if not isinstance(exc, ValueError):
        imap._discard_connection()
    return str(exc) or type(exc).__name__

BulkResult = dict[str, Any]


def validate_uids(uids: list[str]) -> list[str]:
    """Validate every UID and remove duplicates (the first occurrence is kept)."""
    if not uids:
        raise ValueError(i18n.t('Ange minst ett UID'))
    if len(uids) > MAX_UIDS:
        raise ValueError(i18n.t(
                'För många UID:n ({len}) — högst {MAX_UIDS} per anrop',
                len=len(uids),
                MAX_UIDS=MAX_UIDS,
            ))
    unique: list[str] = []
    for uid in uids:
        _strict_uid(uid)
        if uid not in unique:
            unique.append(uid)
    return unique


def _strict_uid(uid) -> str:
    # isascii/isdigit on top of _validate_uid: the UIDs are joined into a UID set,
    # so a trailing line break or a Unicode digit must not slip through
    if not (isinstance(uid, str) and uid.isascii() and uid.isdigit()):
        raise ValueError(i18n.t(
                'Ogiltigt UID: {uid!r} — måste vara ett heltal',
                uid=uid,
            ))
    return _validate_uid(uid)


def uid_set(uids: list[str]) -> str:
    """UID set for an IMAP command, e.g. "1,5,9". Every UID is validated again."""
    if not uids:
        raise ValueError(i18n.t('Tomt UID-set'))
    return ",".join(_strict_uid(uid) for uid in uids)


def missing_error(uid: str, mailbox: str) -> str:
    return (
        f"Inget meddelande med UID {uid} i {mailbox}. "
        "UID:n gäller per mapp — kontrollera att mailbox är samma mapp som UID:t kom från."
    )


def result(uids: list[str], ok: list[str], failed: list[dict[str, str]]) -> BulkResult:
    """Sort ok and failed in the same order as uids."""
    order = {uid: i for i, uid in enumerate(uids)}
    return {
        "ok": sorted(set(ok), key=order.__getitem__),
        "failed": sorted(failed, key=lambda f: order[f["uid"]]),
    }


def single(res: BulkResult) -> bool:
    """The return form for a single UID: True, or ValueError with the error."""
    if res["failed"]:
        raise ValueError(res["failed"][0]["error"])
    return True


async def existing_uids(imap: IMAPClient, mailbox: str, uids: list[str]) -> tuple[list[str], list[dict[str, str]]]:
    """Split the UIDs into those that exist in the selected mailbox and those that are missing.

    Bridge answers OK to UID STORE/COPY/MOVE/EXPUNGE even for UIDs that do not
    exist, so without the check they would be reported as successful. A refused
    FETCH gives ValueError for the whole call — then nothing has been written.
    """
    resp = await imap._uid("fetch", uid_set(uids), "(UID)")
    _require_ok(resp, i18n.t('Kontrollen av UID:n i {mailbox}', mailbox=mailbox))
    seen: set[int] = set()
    for line in resp.lines:
        m = _UID_RE.search(_decode(line))
        if m:
            seen.add(int(m.group(1)))
    found = [uid for uid in uids if int(uid) in seen]
    missing = [{"uid": uid, "error": missing_error(uid, mailbox)} for uid in uids if int(uid) not in seen]
    return found, missing


def fail_all(uids: list[str], error: str) -> list[dict[str, str]]:
    return [{"uid": uid, "error": error} for uid in uids]


def _failure(what: str, resp) -> str:
    return f"{what} misslyckades ({resp.result}): {_response_text(resp)}"


async def _split_after_failure(
    imap: IMAPClient, mailbox: str, uids: list[str], error: str
) -> tuple[list[str], list[dict[str, str]]]:
    """After a refused MOVE/EXPUNGE: the UIDs that are still in the mailbox failed.

    Bridge may have carried out part of the command; the UIDs that are no
    longer in the mailbox count as done. If it cannot be checked, all count
    as failed.
    """
    try:
        left, _ = await existing_uids(imap, mailbox, uids)
    except ValueError as exc:
        return [], fail_all(uids, i18n.t('{error} (kunde inte kontrollera vilka som genomfördes: {exc})', error=error, exc=exc))
    left_set = set(left)
    return [u for u in uids if u not in left_set], fail_all(left, error)


async def store_flags(
    imap: IMAPClient, mailbox: str, uids: list[str], flags: str, add: bool, what: str
) -> BulkResult:
    """UID STORE ±FLAGS on the UIDs that exist in mailbox, in one command. Requires the lock."""
    uids = validate_uids(uids)
    _quote_mailbox(mailbox)
    await imap._ensure_connected()
    await imap._select(mailbox)
    found, failed = await existing_uids(imap, mailbox, uids)
    ok: list[str] = []
    if found:
        resp = await imap._uid("store", uid_set(found), "+FLAGS" if add else "-FLAGS", flags)
        if resp.result == "OK":
            ok = found
        else:
            failed += fail_all(found, _failure(f"{what} i {mailbox}", resp))
    return result(uids, ok, failed)


@_serialized
@policy.write_operation("set_flags")
async def set_flags(imap: IMAPClient, mailbox: str, uids: list[str], flags: str, add: bool) -> BulkResult:
    """Set or remove flags (e.g. \\Seen) on several emails in the same mailbox."""
    return await store_flags(imap, mailbox, uids, flags, add, i18n.t('Ändringen av flaggorna'))


async def already_in_target(
    imap: IMAPClient, mailbox: str, uids: list[str], target: str
) -> tuple[list[str], list[dict[str, str]]]:
    """(UIDs whose email is already in target, failed for UIDs where it cannot be decided).

    uids exist in the selected mailbox mailbox. Only applies when target is Trash
    or Drafts: if an email is moved there that is already there, Bridge (gluon)
    first removes it from there, and Proton then answers "Message does not exist"
    (Code=2501) — the email is then permanently deleted. It happens live with an
    email to yourself, which is ONE Proton email with both Inbox and Sent: after
    the INBOX copy has been moved to Trash, Bridge's Sent view shows it for
    another 20–40 s (the event fetch).

    The emails are recognised by X-Pm-Internal-Id (Proton's email id), with
    Message-ID, time and size as a fallback when the id is missing
    (imap_labels._find_in_label). Fail-closed both ways: if there are several
    emails in target that cannot be told apart from the source, the email is not
    moved, but it does not count as done either — it ends up in failed with an
    explanation. UIDs that lack both id and Message-ID are not checked. The
    mailbox mailbox is selected again afterwards. A refused FETCH or SEARCH
    gives ValueError — then nothing has been written.
    """
    if _mailbox_key(target) not in _READD_DELETES or not uids:
        return [], []
    from .imap_labels import AMBIGUOUS, _fetch_identities_by_uid, _find_in_label, searchable

    identities = await _fetch_identities_by_uid(imap, mailbox, uids)
    sources = {uid: identities[uid] for uid in uids if uid in identities and searchable(identities[uid])}
    if not sources:
        return [], []
    await imap._select(target)
    found, errors = await _find_in_label(imap, target, sources)
    await imap._select(mailbox)
    unclear = [
        {"uid": uid, "error": (
            f"UID {uid} i {mailbox} flyttades inte till {target}: det går inte att avgöra om "
            f"mejlet redan ligger där. {target} har flera mejl med samma Message-ID, tid och "
            f"storlek, och en flytt dit av ett mejl som redan ligger där raderar det permanent. "
            f"Kontrollera {target} med list_emails och flytta mejlet själv om det behövs."
        )}
        for uid, error in errors.items() if AMBIGUOUS in error
    ]
    return [uid for uid in sources if uid in found], unclear


def already_there_note(uids: list[str], mailbox: str, target: str) -> str:
    """The explanation in the answer when emails were already in target and left untouched."""
    where = "papperskorgen (Trash)" if _mailbox_key(target) == "trash" else target
    which = "det" if len(uids) == 1 else "dem"
    return (
        f"UID {', '.join(uids)} i {mailbox} ligger redan i {where}: det är samma Proton-mejl "
        f"som syns i båda vyerna, t.ex. ett mejl till sig själv som ligger i både INBOX och Sent. "
        f"Inget skickades till Bridge för {which}, eftersom en ny flytt dit skulle radera "
        f"mejlet permanent. Bridge-vyn uppdateras inom ~40 s."
    )


async def _move_found(imap: IMAPClient, mailbox: str, uids: list[str], target: str) -> BulkResult:
    quoted_target = _quote_mailbox(target)
    await imap._ensure_connected()
    await imap._select(mailbox)
    found, failed = await existing_uids(imap, mailbox, uids)
    skipped, unclear = await already_in_target(imap, mailbox, found, target)
    failed += unclear
    held = set(skipped) | {f["uid"] for f in unclear}
    to_move = [uid for uid in found if uid not in held]
    ok: list[str] = list(skipped)
    if to_move:
        resp = await imap._uid("move", uid_set(to_move), quoted_target)
        if resp.result == "OK":
            ok += to_move
        else:
            moved, more = await _split_after_failure(
                imap, mailbox, to_move, _failure(i18n.t('Flytten från {mailbox} till {target}', mailbox=mailbox, target=target), resp)
            )
            ok += moved
            failed += more
    res = result(uids, ok, failed)
    if skipped:
        res["note"] = already_there_note(skipped, mailbox, target)
    return res


@_serialized
@policy.write_operation("move", destructive=True)
async def move(imap: IMAPClient, mailbox: str, uids: list[str], target: str) -> BulkResult:
    """Move several emails with one UID MOVE. The same guards as move_message, for every UID."""
    uids = validate_uids(uids)
    _quote_mailbox(mailbox)
    _quote_mailbox(target)
    _check_move(mailbox, target)
    return await _move_found(imap, mailbox, uids, target)


@_serialized
@policy.write_operation("delete", destructive=True)
async def delete(imap: IMAPClient, mailbox: str, uids: list[str], permanent: bool = False) -> BulkResult:
    """Move several emails to Trash, or delete them permanently from Trash/Drafts.

    The same guards and texts as IMAPClient.delete_message. Permanent deletion
    is done with UID STORE \\Deleted + UID EXPUNGE on exactly those UIDs, never
    with EXPUNGE on the whole mailbox.
    """
    uids = validate_uids(uids)
    _quote_mailbox(mailbox)
    key = _mailbox_key(mailbox)
    if not permanent:
        if key == "trash":
            raise ValueError(
                i18n.t('Mejlet ligger redan i Trash. Använd permanent=True för att radera det permanent.')
            )
        _check_move(mailbox, "Trash")
        return await _move_found(imap, mailbox, uids, "Trash")

    if key not in _READD_DELETES:
        raise ValueError(
            i18n.t(
                'Permanent radering görs bara i Trash eller Drafts, inte i {mailbox}. Ta bort mejlet '
                'utan permanent först, så hamnar det i Trash.',
                mailbox=mailbox,
            )
        )
    await imap._ensure_connected()
    await imap._select(mailbox)
    found, failed = await existing_uids(imap, mailbox, uids)
    ok: list[str] = []
    if found:
        ok, more = await permanent_delete_found(imap, mailbox, found, f"Den permanenta raderingen i {mailbox}")
        failed += more
    return result(uids, ok, failed)


# Bridge's answer when the Proton API says "Message does not exist" (go-proton-api,
# UnlabelMessages). Live it came for a whole batch of permanent deletions in
# Trash, and the emails still disappeared from Trash at Bridge's next event fetch.
_DOES_NOT_EXIST = "Code=2501"
_FLAGS_RE = re.compile(r"FLAGS\s*\(([^)]*)\)", re.IGNORECASE)
ALL_MAIL = "All Mail"
TRASH = "Trash"


async def permanent_delete_found(
    imap: IMAPClient, mailbox: str, found: list[str], what: str
) -> tuple[list[str], list[dict[str, str]]]:
    """UID STORE \\Deleted + UID EXPUNGE on found, which are in the selected mailbox (Trash/Drafts).

    Returns (ok, failed). If Bridge refuses EXPUNGE, \\Deleted is removed again
    and it is checked which UIDs are gone anyway. Never EXPUNGE without a UID.

    If the error is Code=2501 ("Message does not exist"), Bridge (connector.go)
    has done UnlabelMessages for the whole batch and stopped BEFORE DeleteMessage:
    the email that was already deleted in Proton gives the error, and every other
    email in the batch — ordinary ones as well as drafts — loses the folder but is
    not deleted. They remain in All Mail without a folder. Therefore: the identity
    is fetched while the emails are visible, then we wait at most
    imap_client._GONE_TIMEOUT seconds until they have disappeared from the mailbox
    (Bridge only shows the change after the next event fetch, every 20–40
    seconds), and a vanished email only counts as deleted when it is not in All
    Mail either. If it is still there it is deleted via Trash (_settle_vanished).
    If it cannot be decided, the email ends up in failed with an explanation,
    never in ok.

    Requires the lock. During the wait it is released between the checks
    (_wait_until_gone), so that other tools are not blocked; the call as a whole
    can still take ~50 s.
    """
    targets = uid_set(found)
    resp = await imap._uid("store", targets, "+FLAGS", r"(\Deleted)")
    if resp.result != "OK":
        return [], fail_all(found, _failure(f"Borttagningsmarkeringen i {mailbox}", resp))
    resp = await imap._uid("expunge", targets)
    if resp.result == "OK":
        return found, []
    # Do not leave \Deleted behind: the next EXPUNGE in the mailbox would otherwise take the emails
    await imap._uid("store", targets, "-FLAGS", r"(\Deleted)")
    error = _failure(what, resp)
    if _DOES_NOT_EXIST not in _response_text(resp):
        return await _split_after_failure(imap, mailbox, found, error)
    identities = await _identities_for_check(imap, mailbox, found)
    vanished, failed = await _split_after_failure(imap, mailbox, found, error)
    if failed and not any(_UNCHECKED in f["error"] for f in failed):
        gone, failed = await _wait_until_gone(imap, mailbox, [f["uid"] for f in failed], error)
        vanished += gone
    ok, more = await _settle_vanished(imap, mailbox, vanished, identities)
    return ok, failed + more


# In the error from _split_after_failure when the mailbox could not be checked
_UNCHECKED = "kunde inte kontrollera vilka som genomfördes"


async def _identities_for_check(imap: IMAPClient, mailbox: str, uids: list[str]) -> dict[str, dict] | str:
    """The identity (imap_labels._parse_identities) for uids in the selected mailbox, or the error as text."""
    from .imap_labels import _fetch_identities_by_uid  # imap_labels builds on this module

    try:
        return await _fetch_identities_by_uid(imap, mailbox, uids)
    except ValueError as exc:
        return str(exc)


async def _wait_until_gone(
    imap: IMAPClient, mailbox: str, uids: list[str], error: str
) -> tuple[list[str], list[dict[str, str]]]:
    """Wait until the UIDs are no longer in mailbox, at most _GONE_TIMEOUT seconds.

    Requires the lock. The wait between the checks happens without the lock
    (_sleep_unlocked), so that other tools do not stand still for up to 45 s;
    every check is made with the lock. The mailbox is selected again before each
    check — another call may have selected another mailbox, and Bridge's queued
    changes only show then. \\Deleted has already been removed, so an EXPUNGE
    from another call cannot take the emails.
    Returns (gone, failed with error for those that remain).
    """
    from . import imap_client  # read at call time, so that the tests can shorten the times

    timeout = imap_client._GONE_TIMEOUT
    deadline = time.monotonic() + timeout
    left = uids
    while True:
        await _sleep_unlocked(imap, imap_client._GONE_INTERVAL)
        try:
            await imap._ensure_connected()
            await imap._select(mailbox)
            left, _ = await existing_uids(imap, mailbox, left)
        except BEST_EFFORT_ERRORS as exc:
            detail = drop_connection_after(imap, exc)
            left_set = set(left)
            return [u for u in uids if u not in left_set], fail_all(left, f"{error} ({_UNCHECKED}: {detail})")
        if not left or time.monotonic() >= deadline:
            break
    left_set = set(left)
    note = f" Mejlet finns kvar i {mailbox} efter {timeout:g} s väntan på att Bridge skulle ta bort det."
    return [u for u in uids if u not in left_set], fail_all(left, error + note)


async def _sleep_unlocked(imap: IMAPClient, seconds: float) -> None:
    """Sleep without the client's lock and hold it again afterwards. Requires the lock.

    Like get_thread, which takes the lock per step: a call that only waits for
    Bridge should not block other tools. If the wait is cancelled, the lock is
    still taken back before the cancellation propagates, so that _serialized releases it.
    """
    imap._lock.release()
    try:
        await asyncio.sleep(seconds)
    finally:
        await imap._lock.acquire()


def _maybe_in_all_mail(uid: str, mailbox: str, why: str) -> str:
    return (
        f"Mejlet med UID {uid} försvann ur {mailbox}, men {why}. Bridge svarade Code=2501 och "
        f"avbröt då raderingen: mejlen i samma omgång kan ha tappat {mailbox} utan att raderas, "
        f"och ligger i så fall kvar i All Mail utan mapp. Kontrollera All Mail (search_emails "
        f"med mailbox=\"All Mail\") och radera mejlet därifrån via Trash om det finns kvar."
    )


async def _settle_vanished(
    imap: IMAPClient, mailbox: str, vanished: list[str], identities: dict[str, dict] | str
) -> tuple[list[str], list[dict[str, str]]]:
    """Decide whether the emails that vanished from mailbox after Code=2501 are really deleted.

    An email is deleted when it is not in All Mail either. If it is still there
    (orphaned: live it was seen for a draft, and per Bridge's connector.go it
    applies to every email in the batch), it is put back in Trash with UID COPY
    from All Mail and deleted there with UID STORE \\Deleted + UID EXPUNGE on
    exactly that UID (_delete_orphan). Returns (ok, failed).
    """
    from .imap_labels import AMBIGUOUS, _find_in_label, searchable

    if not vanished:
        return [], []
    if isinstance(identities, str):
        why = f"det gick inte att hämta dess identitet för kontrollen i All Mail ({identities})"
        return [], [{"uid": uid, "error": _maybe_in_all_mail(uid, mailbox, why)} for uid in vanished]
    failed = [
        {"uid": uid, "error": _maybe_in_all_mail(
            uid, mailbox, i18n.t(
                'det saknar både X-Pm-Internal-Id och Message-ID, så det går inte att leta upp i All '
                'Mail',
            )
        )}
        for uid in vanished if not searchable(identities.get(uid, {}))
    ]
    sources = {uid: identities[uid] for uid in vanished if searchable(identities.get(uid, {}))}
    if not sources:
        return [], failed
    try:
        # The wait may have discarded the connection (timeout) or released the lock
        await imap._ensure_connected()
        await imap._select(ALL_MAIL)
        orphans, errors = await _find_in_label(imap, ALL_MAIL, sources)
    except BEST_EFFORT_ERRORS as exc:
        detail = drop_connection_after(imap, exc)
        logger.warning("Kunde inte kontrollera i All Mail efter Code=2501: %s", detail)
        why = f"kontrollen i All Mail misslyckades ({detail})"
        return [], failed + [{"uid": uid, "error": _maybe_in_all_mail(uid, mailbox, why)} for uid in sources]
    ok = [uid for uid, error in errors.items() if AMBIGUOUS not in error]
    failed += [
        {"uid": uid, "error": _maybe_in_all_mail(
            uid, mailbox, i18n.t(
                'All Mail har flera mejl som inte går att skilja från det, så det går inte att avgöra '
                'om det raderades',
            )
        )}
        for uid, error in errors.items() if AMBIGUOUS in error
    ]
    pending = list(orphans.items())
    for i, (src_uid, all_mail_uid) in enumerate(pending):
        try:
            problem = await _delete_orphan(imap, src_uid, all_mail_uid, sources[src_uid])
        except BEST_EFFORT_ERRORS as exc:
            # The connection may be gone (_select discards it on error): stop here
            # and report the rest, but keep what has already been decided
            detail = drop_connection_after(imap, exc)
            logger.warning("Återställningen via Trash avbröts: %s", detail)
            why = (
                f"det låg kvar i All Mail utan mapp och raderingen via Trash avbröts ({detail}); "
                "det kan ligga kvar i Trash eller bara i All Mail"
            )
            failed += [
                {"uid": uid, "error": _maybe_in_all_mail(uid, mailbox, why)} for uid, _ in pending[i:]
            ]
            break
        if problem:
            failed.append({"uid": src_uid, "error": (
                f"Mejlet med UID {src_uid} försvann ur {mailbox} men Proton raderade det inte: det låg "
                f"kvar i All Mail utan mapp (UID {all_mail_uid} där). Det händer med alla mejl, även "
                f"utkast, i en omgång där Bridge svarar Code=2501. Ett nytt försök via Trash "
                f"misslyckades: {problem}. Mejlet kan ligga kvar i Trash eller bara i All Mail."
            )})
        else:
            ok.append(src_uid)
    return ok, failed


async def _delete_orphan(imap: IMAPClient, src_uid: str, all_mail_uid: str, identity: dict) -> str | None:
    """COPY from All Mail to Trash and permanent deletion there. None if it worked."""
    from .imap_labels import _find_in_label

    # Selected again for every email: the previous round ended in Trash
    await imap._select(ALL_MAIL)
    resp = await imap._uid("copy", uid_set([all_mail_uid]), _quote_mailbox(TRASH))
    if resp.result != "OK":
        return _failure(i18n.t('Kopieringen till {TRASH}', TRASH=TRASH), resp)
    await imap._select(TRASH)
    found, errors = await _find_in_label(imap, TRASH, {src_uid: identity})
    if src_uid not in found:
        return f"mejlet hittades inte entydigt i {TRASH} efter kopieringen"
    trash_uid = uid_set([found[src_uid]])
    resp = await imap._uid("store", trash_uid, "+FLAGS", r"(\Deleted)")
    if resp.result != "OK":
        return _failure(f"Borttagningsmarkeringen i {TRASH}", resp)
    resp = await imap._uid("expunge", trash_uid)
    if resp.result != "OK":
        await imap._uid("store", trash_uid, "-FLAGS", r"(\Deleted)")
        return _failure(f"Den permanenta raderingen i {TRASH}", resp)
    return None
