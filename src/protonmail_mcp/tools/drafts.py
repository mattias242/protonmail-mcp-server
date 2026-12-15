"""Drafts as a safe workflow: Claude writes, the human reviews and sends.

The drafts are put in Drafts with IMAP APPEND. Bridge makes them real drafts
in Proton, where they can be read, changed and sent. Existing drafts are
listed with list_emails(mailbox="Drafts") and read with get_email(uid, mailbox="Drafts").
"""
import email
import email.policy
import logging
from collections.abc import Sequence
from email.message import EmailMessage, Message
from typing import Any, Literal

from .. import i18n
from .._sdk import Context

from .. import imap_drafts
from ..email_parser import decode_header_value
from ..sanitize import clean_text
from ..smtp_client import (
    _build_message,
    prepared_recipients,
    _recipient_lists,
    _to_address,
    _validate_email_addr,
    _validate_subject,
)
from . import _get_app, ADDS, DESTRUCTIVE, SENDS, tool
from ._types import Mailbox, OptionalStr
from ._uids import Uid
from .reply import _MSGID_RE, _forward_parts, _msg_ids, _parse_original, build_forward, build_reply

logger = logging.getLogger(__name__)

DRAFTS = imap_drafts.DRAFTS
# Bridge shows Proton IDs as <id@protonmail.internalid> (pkg/message/build.go)
_INTERNAL_ID_DOMAIN = "protonmail.internalid"


def _not_found(uid: str, mailbox: str) -> ValueError:
    return ValueError(
        f"Inget meddelande med UID {uid} i {mailbox}. "
        "UID:n gäller per mapp — kontrollera att mailbox är samma mapp som UID:t kom från."
    )


def _build_draft(
    app,
    *,
    to: str | Sequence[str] | None,
    subject: str,
    body: str,
    body_html: str | None = None,
    cc: str | Sequence[str] | None = None,
    bcc: str | Sequence[str] | None = None,
    reply_to: str | None = None,
    additional_headers: dict[str, str] | None = None,
    attachments: Sequence[Message] | None = None,
    inline_parts: Sequence[Message] | None = None,
) -> EmailMessage:
    """Build the draft with the same validation and builder as send_email.

    The difference from a sent email is that Bcc is kept as a header: the
    draft should show the hidden recipients at review, and send_draft reads
    them from there (and removes the header from what is sent).
    """
    _validate_subject(subject)
    to_list, cc_list, bcc_list = _recipient_lists(to, cc, bcc)
    for addr in to_list + cc_list + bcc_list:
        _validate_email_addr(addr)
    if reply_to:
        _validate_email_addr(reply_to)

    msg = _build_message(
        from_addr=app.smtp.account_address,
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
    if bcc_list:
        msg["Bcc"] = [_to_address(a) for a in bcc_list]
    return msg


def _draft_result(uid: str | None, msg: EmailMessage) -> dict[str, Any]:
    result: dict[str, Any] = {"uid": uid, "mailbox": DRAFTS, "message_id": msg["Message-ID"]}
    if uid is None:
        result["note"] = (
            "Utkastet sparades, men Bridge angav inget UID. Hitta det med "
            'list_emails(mailbox="Drafts").'
        )
    return result


async def _save(app, msg: EmailMessage) -> dict[str, Any]:
    uid = await imap_drafts.append_draft(app.imap, msg.as_bytes(), msg["Message-ID"])
    return _draft_result(uid, msg)


@tool("Skapa utkast", **ADDS)
async def create_draft(
    ctx: Context,
    to: str | list[str],
    subject: str,
    body: str,
    body_html: OptionalStr = None,
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
    reply_to: OptionalStr = None,
) -> dict:
    """Skapa ett utkast i Drafts i stället för att skicka. Ingenting skickas.

    Mejlet byggs exakt som send_email bygger det (samma adressvalidering,
    kodning, Message-ID och avsändare) och sparas i Drafts. Bridge gör det till
    ett riktigt utkast i Proton, som du kan granska, ändra och skicka i Protons
    appar — eller skicka härifrån med send_draft när det är godkänt. Hemliga
    kopior (bcc) sparas i utkastet så att de syns vid granskningen.
    Befintliga utkast listas med list_emails(mailbox="Drafts").

    Args:
        to: Mottagaradress(er) — sträng eller lista
        subject: Ämnesrad
        body: Brödtext i klartext
        body_html: Valfri HTML-version av brödtexten
        cc: Kopia-adress(er)
        bcc: Hemlig kopia-adress(er)
        reply_to: Svarsadress

    Returns:
        {"uid", "mailbox": "Drafts", "message_id"}. uid är utkastets UID i
        Drafts (använd det med update_draft, send_draft eller get_email).
        Kan Bridge inte ange UID:t blir det null och "note" förklarar.

    Raises:
        ValueError: ogiltig adress eller ämnesrad (inget sparas), eller om
            Bridge vägrar spara utkastet.
    """
    app = _get_app(ctx)
    msg = _build_draft(
        app, to=to, subject=subject, body=body, body_html=body_html,
        cc=cc, bcc=bcc, reply_to=reply_to,
    )
    return await _save(app, msg)


@tool("Skapa svarsutkast", **ADDS)
async def create_reply_draft(
    ctx: Context,
    uid: Uid,
    mailbox: Mailbox,
    body: str,
    reply_all: bool = False,
    body_html: OptionalStr = None,
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
    quote_original: bool = True,
) -> dict:
    """Skapa ett svar som utkast i Drafts i stället för att skicka det. Ingenting skickas.

    Svaret byggs exakt som reply_to_email bygger det: samma mottagare (Reply-To,
    annars From; svara alla tar med To och Cc utom ditt eget konto), ett enda
    "Re: ", In-Reply-To och References så att det hamnar i rätt tråd, och
    originalet citerat under texten. Utkastet kan granskas och skickas i
    Proton, eller skickas härifrån med send_draft när det är godkänt.

    Args:
        uid: UID för mejlet att svara på
        mailbox: Mappen som UID:t kom från (obligatorisk). UID:n gäller per mapp.
        body: Svarstexten i klartext
        reply_all: Svara alla — ta även med originalets To och Cc
        body_html: Valfri HTML-version av svarstexten
        cc: Ytterligare kopia-adress(er)
        bcc: Hemlig kopia-adress(er) (sparas i utkastet)
        quote_original: Citera originalet under svaret (standard: True)

    Returns:
        {"uid", "mailbox": "Drafts", "message_id"} för utkastet.

    Raises:
        ValueError: originalet finns inte, ogiltig adress, eller om Bridge
            vägrar spara utkastet.
    """
    app = _get_app(ctx)
    fields = await build_reply(
        app, uid, mailbox, body,
        body_html=body_html, reply_all=reply_all, cc=cc, quote_original=quote_original,
    )
    if fields is None:
        raise _not_found(uid, mailbox)
    return await _save(app, _build_draft(app, **fields, bcc=bcc))


@tool("Skapa vidarebefordringsutkast", **ADDS)
async def create_forward_draft(
    ctx: Context,
    uid: Uid,
    mailbox: Mailbox,
    to: str | list[str],
    body: str = "",
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
) -> dict:
    """Skapa en vidarebefordran som utkast i Drafts i stället för att skicka den.

    Byggs exakt som forward_email: "Fwd: "-ämne, originalet inline under ett
    rubrikblock (text och HTML) och alla bilagor och inbäddade bilder med.
    Ingenting skickas; granska i Proton eller skicka med send_draft.

    Args:
        uid: UID för mejlet att vidarebefordra
        mailbox: Mappen som UID:t kom från (obligatorisk). UID:n gäller per mapp.
        to: Mottagaradress(er)
        body: Valfri text ovanför det vidarebefordrade meddelandet
        cc: Kopia-adress(er)
        bcc: Hemlig kopia-adress(er) (sparas i utkastet)

    Returns:
        {"uid", "mailbox": "Drafts", "message_id"} för utkastet.

    Raises:
        ValueError: originalet finns inte, ogiltig adress, eller om Bridge
            vägrar spara utkastet.
    """
    app = _get_app(ctx)
    fields = await build_forward(app, uid, mailbox, to, body, cc=cc)
    if fields is None:
        raise _not_found(uid, mailbox)
    return await _save(app, _build_draft(app, **fields, bcc=bcc))


def _own_internal_ids(msg: Message) -> set[str]:
    """The draft's own Proton id (X-Pm-Internal-Id), which Bridge sets."""
    return {
        str(value).strip()
        for key, value in msg.raw_items()
        if key.lower() == "x-pm-internal-id" and str(value).strip()
    }


def _internal_ref_id(ref: str) -> str | None:
    """The Proton id in a reference <id@protonmail.internalid>, otherwise None.

    The id is compared exactly (Proton ids are base64 and case-sensitive).
    """
    local, _, domain = ref.strip("<>").rpartition("@")
    return local if domain.lower() == _INTERNAL_ID_DOMAIN else None


def _part_name(part: Message) -> str:
    """The attachment's name for the answer: decoded and cleaned of invisible
    characters and bidi controls (as in get_email), otherwise the MIME type. The attachment itself is not changed."""
    try:
        name = clean_text(decode_header_value(part.get_filename()))
    except Exception:
        name = ""
    return name or part.get_content_type()


def _kept_from_old(old_raw: bytes, body_html: str | None) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """What update_draft carries over from the old draft to the new one.

    Returns (arguments to _build_draft, summary for the answer):
    - In-Reply-To and References, only as clean <msg-id>s (nothing else from
      the raw value can follow into the new draft's headers). The old draft's
      own internal Proton reference (<X-Pm-Internal-Id@protonmail.
      internalid>, which Bridge adds when the draft is fetched) is removed: it
      points to the replaced draft. Other internalid references are kept —
      Bridge finds the original (and the thread) with them at send time.
    - Every part that is not the body (attachments, attached emails, inline
      images), unchanged. Inline images that the new HTML version points to
      with cid: are put next to it; the others become ordinary attachments.
    """
    old = _parse_original(old_raw)
    own_ids = _own_internal_ids(old)
    headers: dict[str, str] = {}
    in_reply_to = _msg_ids(old, "In-Reply-To")
    references = [r for r in _msg_ids(old, "References") if _internal_ref_id(r) not in own_ids]
    if in_reply_to:
        headers["In-Reply-To"] = " ".join(in_reply_to)
    if references:
        headers["References"] = " ".join(references)

    body_parts = [p for p in (old.get_body(("plain",)), old.get_body(("html",))) if p is not None]
    inline, attached = _forward_parts(old, body_parts, body_html or "")
    fields = {
        "additional_headers": headers or None,
        "attachments": attached or None,
        "inline_parts": inline or None,
    }
    summary = {
        "kept_headers": list(headers),
        "kept_attachments": [_part_name(p) for p in attached + inline],
    }
    return fields, summary


@tool("Ersätt utkast", **DESTRUCTIVE)
async def update_draft(
    ctx: Context,
    uid: Uid,
    mailbox: Literal["Drafts"],
    to: str | list[str],
    subject: str,
    body: str,
    body_html: OptionalStr = None,
    cc: str | list[str] | None = None,
    bcc: str | list[str] | None = None,
    reply_to: OptionalStr = None,
) -> dict:
    """Ersätt ett utkast i Drafts med en ny version. Ingenting skickas.

    ERSÄTTS (anges på nytt i varje anrop, som i create_draft): to, subject,
    body, body_html, cc, bcc och reply_to. Ett fält som utelämnas blir tomt —
    ange alltså cc, bcc och body_html igen om de ska vara kvar. Avsändare,
    Date och Message-ID blir nya.

    BEHÅLLS från det gamla utkastet:
    - In-Reply-To och References, så att ett svarsutkast (create_reply_draft)
      stannar i tråden;
    - alla delar som inte är brödtext: bilagor, bifogade mejl och inbäddade
      bilder (t.ex. originalets bilagor i ett vidarebefordringsutkast),
      byte för byte. Inbäddade bilder som body_html pekar på med cid: visas
      i HTML-versionen; utan body_html blir de vanliga bilagor.

    Den nya versionen sparas först. Därefter flyttas det gamla utkastet till
    Trash (UID MOVE) — det raderas inte, så det går att återställa om något
    blev fel. Misslyckas sparandet ligger det gamla utkastet kvar orört.
    Utkastet får ett nytt UID. Bara utkast i Drafts kan uppdateras; hitta dem
    med list_emails(mailbox="Drafts") och läs dem med get_email.

    Args:
        uid: Utkastets UID i Drafts (från create_draft eller list_emails)
        mailbox: Alltid "Drafts" — anges för att bekräfta att UID:t kommer därifrån
        to: Mottagaradress(er) — sträng eller lista
        subject: Ämnesrad
        body: Brödtext i klartext
        body_html: Valfri HTML-version av brödtexten
        cc: Kopia-adress(er)
        bcc: Hemlig kopia-adress(er)
        reply_to: Svarsadress

    Returns:
        {"uid", "mailbox": "Drafts", "message_id", "replaced_uid",
        "replaced_moved_to": "Trash", "kept_headers", "kept_attachments"}
        där uid är det nya utkastets UID, replaced_uid det gamla (som nu
        ligger i Trash), kept_headers de trådheaders som fördes över och
        kept_attachments filnamnen (rensade från osynliga tecken, annars
        MIME-typen) för de delar som följde med.

    Raises:
        ValueError: utkastet finns inte i Drafts, ogiltig adress eller
            ämnesrad (inget ändras), Bridge vägrar spara (det gamla ligger
            kvar), eller det gamla gick inte att flytta till Trash — nekat,
            timeout eller bruten anslutning. Då är det nya utkastet redan
            sparat: felet anger dess UID och Message-ID samt det gamla UID:t.
            Kör då INTE update_draft igen (det skapar ett utkast till).
    """
    if mailbox != DRAFTS:
        raise ValueError(i18n.t(
                'Bara utkast i {DRAFTS} kan uppdateras, inte i {mailbox!r}',
                DRAFTS=DRAFTS,
                mailbox=mailbox,
            ))
    app = _get_app(ctx)
    old_raw = await app.imap.get_message(DRAFTS, uid)
    if old_raw is None:
        raise _not_found(uid, DRAFTS)
    kept, summary = _kept_from_old(old_raw, body_html)
    msg = _build_draft(
        app, to=to, subject=subject, body=body, body_html=body_html,
        cc=cc, bcc=bcc, reply_to=reply_to, **kept,
    )
    # If the draft has changed since it was read (in Proton) it has a new
    # UID — IMAP messages never change — and then replace_draft stops with
    # "Inget meddelande med UID …" instead of replacing the wrong version.
    new_uid = await imap_drafts.replace_draft(app.imap, uid, msg.as_bytes(), msg["Message-ID"])
    return {
        **_draft_result(new_uid, msg),
        "replaced_uid": uid,
        "replaced_moved_to": imap_drafts.TRASH,
        **summary,
    }


@tool("Skicka utkast", **SENDS)
async def send_draft(
    ctx: Context,
    uid: Uid,
    mailbox: Literal["Drafts"],
) -> dict:
    """Skicka ett utkast ur Drafts exakt som det ligger där, och ta sedan bort det.

    Använd först när utkastet är granskat och godkänt. Utkastet hämtas ur
    Drafts (med eventuella ändringar som gjorts i Proton) och skickas över
    SMTP till adresserna i To, Cc och Bcc — exakt de som get_email visar för
    utkastet. Bcc-headern tas bort ur det som skickas, så de hemliga
    mottagarna syns inte för de andra. Bridge lägger det skickade mejlet i Sent.

    Ett utkast vägras (inget skickas) om To, Cc eller Bcc förekommer mer än
    en gång, eller om en adress inte kan tolkas entydigt (get_email skulle
    visa andra adresser än de som rubriken innehåller). Skriv då om
    adresserna med update_draft.

    Efter skicket tas utkastet bort ur Drafts. Ett utkast som Bridge visar
    (med <id@protonmail.internalid> i References) tar Bridge själv bort när
    skicket lyckats; finns utkastet då inte längre räknas det som borttaget.
    Finns det kvar raderas det permanent härifrån. Hitta utkast med
    list_emails(mailbox="Drafts").

    Misslyckas skicket ligger utkastet kvar orört. Vägrar servern bara några
    mottagare har mejlet ändå gått till de övriga: felet anger vilka, och
    utkastet ligger kvar — skicka då inte om det till alla.

    Args:
        uid: Utkastets UID i Drafts (från create_draft eller list_emails)
        mailbox: Alltid "Drafts" — anges för att bekräfta att UID:t kommer därifrån

    Returns:
        {"sent": True, "message_id", "recipients", "draft_deleted"} där
        recipients är {"to": [...], "cc": [...], "bcc": [...]}: exakt de
        adresser mejlet skickades till. "note" förklarar när
        Bridge har tagit bort utkastet i Proton men Drafts ännu inte visar
        det. Gick utkastet inte att ta bort är draft_deleted False och
        "warning" förklarar — mejlet HAR då skickats och ska inte skickas igen.

    Raises:
        ValueError: utkastet finns inte i Drafts, saknar mottagare, har en
            ogiltig adress, dubbla adressrubriker eller en adress som inte
            kan tolkas entydigt (inget skickas).
        SMTPPartialDeliveryError: servern vägrade några av mottagarna.
    """
    if mailbox != DRAFTS:
        raise ValueError(i18n.t(
                'Bara utkast i {DRAFTS} kan skickas, inte i {mailbox!r}',
                DRAFTS=DRAFTS,
                mailbox=mailbox,
            ))
    app = _get_app(ctx)
    raw = await app.imap.get_message(DRAFTS, uid)
    if raw is None:
        raise ValueError(
            i18n.t(
                'Inget utkast med UID {uid} i {DRAFTS}. Hitta utkasten med '
                'list_emails(mailbox="Drafts").',
                uid=uid,
                DRAFTS=DRAFTS,
            )
        )
    msg = email.message_from_bytes(raw, policy=email.policy.SMTP)
    # The same interpretation that get_email shows and that send_prepared_message
    # sends to; duplicate or ambiguous address headers are refused here (nothing is sent)
    recipients = prepared_recipients(msg)
    # Errors here (also partial delivery) propagate and the draft is left in place
    await app.smtp.send_prepared_message(msg)

    result: dict[str, Any] = {
        "sent": True,
        "message_id": msg["Message-ID"],
        "recipients": recipients,
        "draft_deleted": True,
    }
    try:
        await imap_drafts.remove_sent_draft(app.imap, uid)
    except Exception as exc:  # the email has already been sent — it must not look like an error
        if _bridge_deletes_draft(msg):
            # Bridge removed the draft in Proton before SMTP answered OK; Drafts
            # shows it until Bridge has synced, and the deletion there is refused
            logger.info("Utkastet UID %s togs bort av Bridge vid skicket: %s", uid, exc)
            result["note"] = (
                f"Bridge tog bort utkastet i Proton när det skickades. Det kan synas i "
                f"{DRAFTS} en kort stund till, tills Bridge har synkat. Skicka inte igen."
            )
            return result
        logger.warning("Utkastet UID %s skickades men kunde inte tas bort: %s", uid, exc)
        result["draft_deleted"] = False
        result["warning"] = (
            f"Mejlet skickades, men utkastet (UID {uid}) kunde inte tas bort ur "
            f"{DRAFTS}: {exc}. Skicka inte igen — ta bort utkastet med "
            f'delete_email(uid="{uid}", mailbox="Drafts", permanent=True).'
        )
    return result


def _bridge_deletes_draft(msg: Message) -> bool:
    """Will Bridge itself remove the draft when this message is sent?

    Yes if References contains the draft's own Proton id
    (<X-Pm-Internal-Id@protonmail.internalid>): Bridge looks up internal
    references and removes those that are drafts after a successful send
    (internal/services/smtp/smtp.go, getParentID/draftsToDelete).
    """
    own_ids = _own_internal_ids(msg)
    return bool(own_ids) and any(
        _internal_ref_id(ref) in own_ids
        for key, value in msg.raw_items()
        if key.lower() == "references"
        for ref in _MSGID_RE.findall(str(value))
    )
