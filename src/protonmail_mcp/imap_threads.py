"""Conversations (threads) for an email, built from the Message-ID chain.

Bridge lacks IMAP THREAD, so the thread is built here: the email's Message-ID,
In-Reply-To and References give a set of IDs, and All Mail is searched for
emails that have one of them as Message-ID or that refer to any of them. New
emails give new IDs, and the search is repeated until nothing new is found
(with caps on the number of rounds and emails). All Mail is used to include
both received and sent emails.

Verified live (read-only): HEADER Message-ID/In-Reply-To/References search
works in All Mail and takes 3–8 s per SEARCH on ~32,000 emails; an OR chain
with several IDs takes about as long as a single one.

References is controlled by the sender and can contain thousands of made-up
IDs. Therefore there are caps on the number of IDs followed, the number of
SEARCHes and the total time per call, and the IMAP lock is only held during
one search at a time (SELECT + SEARCH + FETCH), so that other tool calls can
run between the searches.
"""
from __future__ import annotations

import json
import re
import time
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Any

from . import i18n
from .imap_client import (
    _FETCH_CHUNK_SIZE,
    _CONTROL_CHAR_RE,
    _imap_quoted,
    _parse_fetch_metadata,
    _quote_mailbox,
    _require_ok,
    _serialized,
    _validate_uid,
)

ALL_MAIL = "All Mail"
# At most this many search rounds (each round is 1+ SEARCH in All Mail, 3–8 s each)
_MAX_ROUNDS = 6
# This many IDs per SEARCH; every ID gives three HEADER keys in the OR chain
_IDS_PER_SEARCH = 20
# Cap per call. An ordinary conversation needs 1–5 SEARCHes (the start email's IDs,
# then the new IDs from the hits); 10 SEARCHes are 30–80 s in All Mail and are
# enough for 200 IDs, as many as max_messages allows emails.
_MAX_SEARCHES = 10
_MAX_IDS = 200
# No new SEARCH is started after this long (each SEARCH also has the client's
# own timeout), so that a call never takes more than about a minute
_TIME_BUDGET_S = 60.0
_clock = time.monotonic
# This many of each email's IDs (its own, In-Reply-To, the root and the nearest
# in References) are searched before the rest of References. Otherwise a single
# email with thousands of made-up IDs could use up the whole budget before the
# IDs that the real emails in the conversation give are searched.
_NEAREST_IDS = 10
_MAX_LIMIT = 200
_THREAD_FIELDS = "DATE FROM TO CC SUBJECT MESSAGE-ID IN-REPLY-TO REFERENCES"
_EXTRA = ("cc", "in-reply-to", "references")
# msg-id per RFC 5322: "<" id-left "@" id-right ">"; in practice anything except
# whitespace, angle brackets and quotes (which would need escaping)
_MSG_ID_RE = re.compile(r'<[^<>\s"\\]+>')
# Bridge puts Proton's own message ID in References. It is not a Message-ID
# and only points to the email itself (checked live).
_PROTON_INTERNAL_SUFFIX = "@protonmail.internalid>"
_MAX_ID_LENGTH = 998


def _message_ids(*values: str | None) -> list[str]:
    """Every msg-id in the values, in order and without duplicates."""
    ids: list[str] = []
    seen: set[str] = set()
    for value in values:
        for msg_id in _MSG_ID_RE.findall(value or ""):
            if (
                msg_id not in seen
                and len(msg_id) <= _MAX_ID_LENGTH
                and not _CONTROL_CHAR_RE.search(msg_id)
                and not msg_id.lower().endswith(_PROTON_INTERNAL_SUFFIX)
            ):
                ids.append(msg_id)
                seen.add(msg_id)
    return ids


def _thread_criteria(ids: list[str]) -> list[str]:
    """SEARCH criteria: emails with any of the IDs as Message-ID, In-Reply-To or References."""
    keys: list[list[str]] = []
    for msg_id in ids:
        quoted = _imap_quoted(msg_id, "Message-ID")
        for header in ("Message-ID", "In-Reply-To", "References"):
            keys.append(["HEADER", header, quoted])
    criteria: list[str] = []
    for i, key in enumerate(keys):
        if i < len(keys) - 1:
            criteria.append("OR")
        criteria += key
    return criteria


def _ids_of(meta: dict[str, Any]) -> list[str]:
    """The email's IDs, the nearest first: its own, In-Reply-To, the root, then References from the end.

    When the cap on the number of IDs is reached, it is the most distant ones
    (and any junk the sender put in the middle of References) that are not searched.
    """
    refs = _message_ids(meta.get("references"))
    return _message_ids(meta["message_id"], meta.get("in_reply_to"), *refs[:1], *refs[:0:-1])


def _belongs(meta: dict[str, Any], known) -> bool:
    """Exact check: the server searches substrings, so "<a@x>" also matches "<ba@x>"."""
    return any(msg_id in known for msg_id in _ids_of(meta))


def _date_key(meta: dict[str, Any]) -> tuple[int, float, int]:
    """Sort key: date (UTC), emails without a parseable date last, then UID."""
    uid = int(meta["uid"]) if meta["uid"].isdigit() else 0
    try:
        when = parsedate_to_datetime(meta["date"])
    except (TypeError, ValueError, IndexError):
        return (1, 0.0, uid)
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (0, when.timestamp(), uid)


def _public(meta: dict[str, Any], mailbox: str) -> dict[str, Any]:
    out = {k: v for k, v in meta.items() if k != "references"}
    out["mailbox"] = mailbox
    return out


async def _fetch_thread_metadata(imap, seqnums: list[str]) -> list[dict[str, Any]]:
    msgs: list[dict[str, Any]] = []
    for start in range(0, len(seqnums), _FETCH_CHUNK_SIZE):
        chunk = seqnums[start:start + _FETCH_CHUNK_SIZE]
        resp = await imap._client.fetch(
            ",".join(chunk), f"(UID FLAGS BODY.PEEK[HEADER.FIELDS ({_THREAD_FIELDS})])"
        )
        _require_ok(resp, i18n.t('Hämtningen av konversationens mejl i {ALL_MAIL}', ALL_MAIL=ALL_MAIL))
        msgs += _parse_fetch_metadata(resp.lines, extra_headers=_EXTRA)
    return msgs


@_serialized
async def _read_start(imap, uid: str, mailbox: str) -> dict[str, Any]:
    await imap._ensure_connected()
    await imap._select(mailbox)
    resp = await imap._uid("fetch", uid, f"(UID FLAGS BODY.PEEK[HEADER.FIELDS ({_THREAD_FIELDS})])")
    _require_ok(resp, i18n.t('Hämtningen av UID {uid} i {mailbox}', uid=uid, mailbox=mailbox))
    start = next((m for m in _parse_fetch_metadata(resp.lines, extra_headers=_EXTRA) if m["uid"] == uid), None)
    if start is None:
        raise ValueError(
            i18n.t(
                'Inget meddelande med UID {uid} i {mailbox}. UID:n gäller per mapp — kontrollera att '
                'mailbox är samma mapp som UID:t kom från.',
                uid=uid,
                mailbox=mailbox,
            )
        )
    return start


@_serialized
async def _search_step(imap, ids: list[str]) -> list[dict[str, Any]]:
    """One SEARCH in All Mail and metadata for the hits, under the lock.

    All Mail is selected again every time: between the steps other calls may
    have selected another mailbox, and the sequence numbers only hold within one step.
    """
    await imap._ensure_connected()
    await imap._select(ALL_MAIL)
    seqnums = await imap._search_seqnums(_thread_criteria(ids))
    return await _fetch_thread_metadata(imap, seqnums)


async def get_thread(imap, uid: str, mailbox: str, max_messages: int = 50) -> dict[str, Any]:
    """Fetch the conversation that the email uid in mailbox belongs to, sorted by date.

    Returns a dict with mailbox, messages (metadata: uid, mailbox, from, to,
    cc, subject, date, message_id, in_reply_to, flags; oldest first), total
    (number of emails found), complete and note. Each email's uid applies in its
    own mailbox field: All Mail, except when the start email lacks a Message-ID —
    then only the start email is returned, with uid and mailbox as given.
    With more than max_messages hits, the start email and the latest are returned.

    The lock is taken per step (the start email, then one SEARCH at a time), not
    for the whole call; see the caps _MAX_IDS, _MAX_SEARCHES and _TIME_BUDGET_S.
    """
    safe_uid = _validate_uid(uid)
    _quote_mailbox(mailbox)
    if isinstance(max_messages, bool) or not isinstance(max_messages, int) or not 1 <= max_messages <= _MAX_LIMIT:
        raise ValueError(i18n.t(
                'max_messages måste vara ett heltal 1–{MAX_LIMIT} (fick {max_messages!r})',
                MAX_LIMIT=_MAX_LIMIT,
                max_messages=max_messages,
            ))

    start = await _read_start(imap, safe_uid, mailbox)
    own_id = _message_ids(start["message_id"])
    if not own_id:
        return {
            "mailbox": mailbox,
            "messages": [_public(start, mailbox)],
            "total": 1,
            "complete": False,
            "note": (
                "Mejlet saknar Message-ID, så konversationen kan inte sökas fram. "
                f"Bara mejlet självt returneras; dess uid gäller i {mailbox}, så läs det "
                f"med get_email(uid, mailbox={json.dumps(mailbox, ensure_ascii=False)})."
            ),
        }

    deadline = _clock() + _TIME_BUDGET_S
    # ID → (level, round, order): level 0 for the nearest IDs in each email,
    # 1 for the rest of References; round = how many steps from the start email
    known: dict[str, tuple[int, int, int]] = {}
    # More IDs than _MAX_IDS from one email can never be searched; they are only counted
    dropped: set[str] = set()

    def learn(meta: dict[str, Any], round_no: int) -> None:
        ids = _ids_of(meta)
        for rank, msg_id in enumerate(ids[:_MAX_IDS]):
            if msg_id not in known:
                known[msg_id] = (0 if rank < _NEAREST_IDS else 1, round_no, len(known))
        dropped.update(msg_id for msg_id in ids[_MAX_IDS:] if msg_id not in known)

    learn(start, 1)
    searched: set[str] = set()
    found: dict[str, dict[str, Any]] = {}
    searches = 0
    stopped: str | None = None
    while len(found) <= max_messages:
        pending = sorted(
            (key, msg_id) for msg_id, key in known.items()
            if msg_id not in searched and key[1] <= _MAX_ROUNDS
        )
        if not pending:
            break
        if searches >= _MAX_SEARCHES or len(searched) >= _MAX_IDS:
            stopped = f"Sökningen avbröts efter {searches} sökningar i {ALL_MAIL} (taket per anrop)."
            break
        if _clock() >= deadline:
            stopped = f"Sökningen avbröts vid tidsgränsen på {_TIME_BUDGET_S:.0f} s."
            break
        batch = [msg_id for _, msg_id in pending[:min(_IDS_PER_SEARCH, _MAX_IDS - len(searched))]]
        metas = await _search_step(imap, batch)
        searches += 1
        searched.update(batch)
        for meta in metas:
            if meta["uid"] in found or not _belongs(meta, known.keys()):
                continue
            found[meta["uid"]] = meta
            # The email was found via the ID in the one nearest the start email
            via = min(known[msg_id][1] for msg_id in _ids_of(meta) if msg_id in known)
            learn(meta, via + 1)
    unsearched = len(known) - len(searched) + len(dropped - known.keys())

    messages = sorted(found.values(), key=_date_key)
    start_in_all_mail = next((m for m in messages if own_id[0] in _message_ids(m["message_id"])), None)
    notes: list[str] = []
    if len(messages) > max_messages:
        keep = messages[-max_messages:]
        if start_in_all_mail is not None and start_in_all_mail not in keep:
            keep = [start_in_all_mail, *messages[-(max_messages - 1):]] if max_messages > 1 else [start_in_all_mail]
        messages = sorted(keep, key=_date_key)
        notes.append(
            f"Konversationen har fler mejl än max_messages ({max_messages}); "
            "startmejlet och de senaste returneras."
        )
    elif stopped or dropped:
        reason = stopped or f"Ett mejl har fler än {_MAX_IDS} ID:n i References; bara de närmaste söktes."
        notes.append(f"{reason} {unsearched} ID:n söktes inte, så fler mejl kan finnas.")
    elif unsearched:
        notes.append("Sökningen avbröts efter maximalt antal rundor; fler mejl kan finnas.")
    if start_in_all_mail is None:
        notes.append(f"Startmejlet hittades inte i {ALL_MAIL}.")

    return {
        "mailbox": ALL_MAIL,
        "messages": [_public(m, ALL_MAIL) for m in messages],
        "total": len(found),
        "complete": not (unsearched or len(found) > max_messages),
        "note": " ".join(notes) or None,
    }
