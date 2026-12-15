"""Mailbox names in modified UTF-7 (RFC 3501 §5.1.3).

IMAP sends mailbox names as 7-bit ASCII. Printable ASCII (0x20–0x7E)
stands for itself, except "&", which is written "&-". Everything else is
written as UTF-16BE in base64 between "&" and "-", with "," instead of "/"
and without "=" padding. "Näs" thus becomes "N&AOQ-s".
"""
import base64
import re
from . import i18n

_B64_RE = re.compile(r"[A-Za-z0-9+,]+")


def _is_printable_ascii(ch: str) -> bool:
    return 0x20 <= ord(ch) <= 0x7E


def _b64_run(text: str) -> str:
    try:
        raw = text.encode("utf-16-be")
    except UnicodeEncodeError as e:
        raise ValueError(i18n.t(
                'Ogiltigt tecken (ensam surrogat) i mappnamn: {text!r}',
                text=text,
            )) from e
    return "&" + base64.b64encode(raw).decode("ascii").rstrip("=").replace("/", ",") + "-"


def encode_modified_utf7(name: str) -> str:
    """Encode a readable mailbox name to modified UTF-7."""
    out: list[str] = []
    run: list[str] = []
    for ch in name:
        if _is_printable_ascii(ch):
            if run:
                out.append(_b64_run("".join(run)))
                run.clear()
            out.append("&-" if ch == "&" else ch)
        else:
            run.append(ch)
    if run:
        out.append(_b64_run("".join(run)))
    return "".join(out)


def decode_modified_utf7(wire: str) -> str:
    """Decode a mailbox name in modified UTF-7.

    Strict: raises ValueError if the name is not canonical modified UTF-7,
    so that encode_modified_utf7(decode_modified_utf7(x)) == x always holds.
    """
    out: list[str] = []
    i = 0
    while i < len(wire):
        ch = wire[i]
        if not _is_printable_ascii(ch):
            raise ValueError(i18n.t(
                    'Inte modified UTF-7 (tecken utanför ASCII): {wire!r}',
                    wire=wire,
                ))
        if ch != "&":
            out.append(ch)
            i += 1
            continue
        end = wire.find("-", i + 1)
        if end == -1:
            raise ValueError(i18n.t(
                    "Inte modified UTF-7 (saknar avslutande '-'): {wire!r}",
                    wire=wire,
                ))
        chunk = wire[i + 1:end]
        if not chunk:
            out.append("&")
        else:
            if not _B64_RE.fullmatch(chunk):
                raise ValueError(i18n.t(
                        'Inte modified UTF-7 (ogiltig base64): {wire!r}',
                        wire=wire,
                    ))
            padded = chunk.replace(",", "/") + "=" * (-len(chunk) % 4)
            try:
                out.append(base64.b64decode(padded, validate=True).decode("utf-16-be"))
            except ValueError as e:  # binascii.Error and UnicodeDecodeError
                raise ValueError(i18n.t(
                        'Inte modified UTF-7 ({e}): {wire!r}',
                        e=e,
                        wire=wire,
                    )) from e
        i = end + 1
    name = "".join(out)
    # Catches everything that decodes but is not canonical: base64-encoded
    # printable ASCII, adjacent sequences and padding bits that are not zero
    if encode_modified_utf7(name) != wire:
        raise ValueError(i18n.t(
                'Inte kanonisk modified UTF-7: {wire!r}',
                wire=wire,
            ))
    return name


# Special-use attributes (RFC 6154). Bridge sends them in LIST although
# SPECIAL-USE is not advertised.
_SPECIAL_USE = {a.lower(): a for a in ("\\All", "\\Archive", "\\Drafts", "\\Flagged", "\\Junk", "\\Sent", "\\Trash")}
# \NonExistent (RFC 5258) implies \Noselect
_NOSELECT = {"\\noselect", "\\nonexistent"}


def describe_mailbox(name: str, attributes: list[str]) -> dict:
    """Describe a mailbox from its name and LIST attributes.

    type: "container" for \\Noselect (Folders, Labels and pseudo-parents of
    labels with "/" in the name), "label" for Labels/*, "folder" for Folders/*
    and "system" for Proton's other mailboxes (INBOX, Drafts, Sent, Starred,
    Archive, Spam, Trash, All Mail).
    """
    attrs = {a.lower() for a in attributes}
    selectable = not (attrs & _NOSELECT)
    special_use = next((_SPECIAL_USE[a] for a in sorted(attrs) if a in _SPECIAL_USE), None)
    if not selectable:
        mb_type = "container"
    elif name.startswith("Labels/"):
        mb_type = "label"
    elif name.startswith("Folders/"):
        mb_type = "folder"
    else:
        mb_type = "system"
    return {"name": name, "type": mb_type, "selectable": selectable, "special_use": special_use}
