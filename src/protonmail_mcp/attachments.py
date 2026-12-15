"""The attachment directory: all file access for attachments stays in one directory.

File names in emails are controlled by the sender, and paths to files to send
come from the client (an AI model). Both are treated as untrusted:

- The sender's file name is sanitised to a single clean file name (no path,
  no control or direction characters) before it is used on disk, and an
  existing file is never overwritten — a clash gives a suffix, " (1)".
- A path to send is resolved (symlinks are followed) and must end up inside
  the attachment directory; path traversal, absolute paths outside and
  symlinks pointing out are rejected, as are names with control characters.
- The directory itself must be a real directory that you own and that others
  cannot write to, and the path to it must not go through any symlink (except
  the system's own, such as /var and /tmp on macOS: owned by root, in a
  directory that only root or you can change, and only when the server does
  not itself run as root). Otherwise an unpacked zip that puts the symlink
  "protonmail-mcp -> .." in ~/Downloads is enough for the whole home
  directory to count as "inside". The directory is therefore created as soon
  as the server starts.
- A file to send is opened with O_NOFOLLOW and compared (fstat: device,
  inode, size, mtime and ctime) with the file that was checked, so that it
  cannot be swapped in between — not even on file systems that reuse inode
  numbers. Hard links, file types other than regular files and files that
  look like they contain secrets (keys, .env, .netrc, keychains) are never
  sent.
- A saved file gets com.apple.quarantine on macOS, like files from Mail and
  Safari, so that Gatekeeper and Terminal warn before it is run.
"""
from __future__ import annotations

import email.policy
import logging
import mimetypes
import os
import re
import stat
import sys
import time
import unicodedata
from . import i18n
from collections.abc import Sequence
from email.message import EmailMessage
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, NamedTuple, Optional

from pydantic import Field

if TYPE_CHECKING:
    from .config import Settings

logger = logging.getLogger(__name__)

# Limits for attachments that are sent (send_email, reply_to_email, forward_email).
# Proton accepts at most 25 MB of attachments per email.
MAX_SEND_FILES = 20
MAX_SEND_BYTES = 25 * 1024 * 1024

# Parameter type for the tools: file names/paths inside the attachment directory
AttachmentPaths = Optional[
    Annotated[list[Annotated[str, Field(min_length=1)]], Field(max_length=MAX_SEND_FILES)]
]

# The longest file name in bytes (UTF-8). Most file systems allow 255; the
# margin is enough for the clash suffix " (999)".
_MAX_NAME_BYTES = 200
_MAX_EXTENSION_CHARS = 16
_MAX_COLLISIONS = 1000
_FALLBACK_STEM = "bilaga"
# Characters that Windows and many sync tools do not accept in file names
_RESERVED_CHARS_RE = re.compile(r'[<>:"|?*]')
# Device names that Windows interprets as devices whatever the file extension
_WINDOWS_DEVICES = frozenset(
    ["CON", "PRN", "AUX", "NUL"]
    + [f"COM{i}" for i in range(1, 10)]
    + [f"LPT{i}" for i in range(1, 10)]
)


def _is_unsafe_char(ch: str) -> bool:
    """Control characters (Cc), format/direction characters such as U+202E (Cf),
    line separators (Zl, Zp), and surrogate, private-use and unassigned characters."""
    return unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}


def _extension_for(content_type: str | None) -> str:
    if content_type:
        ext = mimetypes.guess_extension(content_type.lower(), strict=False)
        if ext:
            return ext
    return ".bin"


def _truncate_utf8(text: str, max_bytes: int) -> str:
    encoded = text.encode("utf-8")[:max_bytes]
    return encoded.decode("utf-8", errors="ignore")


def _strip_dots_and_space(text: str) -> str:
    r"""Remove leading dots (hidden files, "..") and trailing dots, also
    mixed with whitespace such as " . .hidden". Linear time — a regex such as
    [\s.]+$ becomes quadratic on long runs, and the sender controls the name."""
    start, end = 0, len(text)
    while start < end and (text[start] == "." or text[start].isspace()):
        start += 1
    while end > start and (text[end - 1] == "." or text[end - 1].isspace()):
        end -= 1
    return text[start:end]


def sanitize_filename(name: str | None, content_type: str | None = None) -> str:
    """Turn a sender-controlled file name into a safe file name without a path.

    Keeps only the last component after / or \\, removes unsafe characters,
    leading dots (no hidden files, no "..") and trailing dots and whitespace.
    If nothing is left, "bilaga" is used with a file extension guessed from
    content_type.
    """
    text = unicodedata.normalize("NFC", name or "")
    text = "".join(ch for ch in text if not _is_unsafe_char(ch))
    text = re.split(r"[/\\]", text)[-1]
    text = _RESERVED_CHARS_RE.sub("_", text)
    text = _strip_dots_and_space(text)
    if not text:
        return _FALLBACK_STEM + _extension_for(content_type)
    stem, dot, ext = text.rpartition(".")
    if not dot or not stem or len(ext) > _MAX_EXTENSION_CHARS:
        stem, ext = text, ""
    if stem.split(".")[0].upper() in _WINDOWS_DEVICES:
        stem = "_" + stem
    suffix = f".{ext}" if ext else ""
    stem = _truncate_utf8(stem, _MAX_NAME_BYTES - len(suffix.encode("utf-8"))).rstrip(". ")
    return (stem or _FALLBACK_STEM) + suffix


def _numbered(name: str, n: int) -> str:
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem:
        return f"{name} ({n})"
    return f"{stem} ({n}).{ext}"


# Defence in depth: files that look like they contain secrets are not sent
# even if they are in the attachment directory (e.g. if PROTONMAIL_ATTACHMENT_DIR
# points to the home directory). Compared case-insensitively, per path component.
_SENSITIVE_NAMES = frozenset({".ssh", ".gnupg", ".aws", ".netrc", ".env"})
_SENSITIVE_EXTENSIONS = frozenset({".pem", ".key"})
_PRIVATE_KEY_RE = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")

_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)


def _current_uid() -> int | None:
    getuid = getattr(os, "getuid", None)
    return getuid() if getuid else None


def _is_sensitive_part(part: str) -> bool:
    """A path component that looks like it is or holds secrets.

    id_* only counts without a file extension or with .pub (id_rsa, id_ed25519,
    id_ecdsa_sk.pub) — id_kort.pdf is an ordinary file.
    """
    low = part.lower()
    if low in _SENSITIVE_NAMES or low.startswith(".env.") or "keychain" in low:
        return True
    suffix = Path(low).suffix
    if low.startswith("id_") and suffix in ("", ".pub"):
        return True
    return suffix in _SENSITIVE_EXTENSIONS


def _refuse_secret(name: str, why: str) -> ValueError:
    return ValueError(
        f"{name!r} ser ut att innehålla hemligheter ({why}) och skickas inte som "
        "bilaga. Vill du verkligen skicka den: gör det själv från Proton."
    )


_QUARANTINE_ATTR = b"com.apple.quarantine"


def _is_macos() -> bool:
    return sys.platform == "darwin"


def _quarantine_value(now: float | None = None) -> bytes:
    """The value Safari and Mail write: flags;time (hex);program;(uuid)."""
    stamp = int(time.time() if now is None else now)
    return f"0083;{stamp:x};protonmail-mcp;".encode("ascii")


def _fsetxattr(fd: int, name: bytes, value: bytes) -> None:
    """fsetxattr(2) on macOS via ctypes — os.setxattr does not exist there."""
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    func = libc.fsetxattr  # AttributeError if the symbol is missing
    func.argtypes = [
        ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p,
        ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int,
    ]
    func.restype = ctypes.c_int
    if func(fd, name, value, len(value), 0, 0) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def _mark_quarantined(fd: int, path: Path) -> None:
    """Set com.apple.quarantine on a newly saved file (macOS only).

    An error does not stop the save; it is logged as a warning.
    """
    if not _is_macos():
        return
    try:
        _fsetxattr(fd, _QUARANTINE_ATTR, _quarantine_value())
    except (OSError, AttributeError) as exc:
        logger.warning("Kunde inte sätta karantänmärkning på %s: %s", path, exc)


def _is_system_symlink(link: Path, st: os.stat_result) -> bool:
    """A symlink owned by the system, such as /var and /tmp on macOS.

    It must be owned by root and lie in a directory that only root or you can
    change (no one else can then swap it). If the process itself runs as root,
    no symlink is accepted: then every symlink it, or a zip it unpacks,
    creates is owned by root, and the owner does not tell the system's apart
    from others'.
    """
    uid = _current_uid()
    if st.st_uid != 0 or uid == 0:
        return False
    try:
        parent = os.lstat(link.parent)
    except OSError:
        return False
    return parent.st_uid in (0, uid) and not parent.st_mode & 0o022


class _CheckedFile(NamedTuple):
    path: Path  # resolved, without symlinks
    stat: os.stat_result  # lstat vid kontrollen
    relative: Path  # relativt bilagekatalogen


class AttachmentStore:
    """Reads and writes attachments, only inside ``root``."""

    def __init__(self, root: Path | str, max_inline_bytes: int = 1024 * 1024) -> None:
        self.root = Path(root).expanduser()
        self.max_inline_bytes = max_inline_bytes

    @classmethod
    def from_settings(cls, settings: Settings) -> AttachmentStore:
        return cls(settings.attachment_dir, max_inline_bytes=settings.attachment_max_inline_bytes)

    def _check_root_stat(self, st: os.stat_result) -> None:
        """The root must be a real directory that you own and that only you can
        write to. Used both on lstat (before) and fstat (after opening)."""
        if stat.S_ISLNK(st.st_mode):
            raise ValueError(
                i18n.t(
                    'Bilagekatalogen {root} är en symlänk och används inte (en uppackad zip i Downloads '
                    'kan lägga dit en sådan). Ta bort länken, eller sätt PROTONMAIL_ATTACHMENT_DIR till en '
                    'riktig katalog.',
                    root=self.root,
                )
            )
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError(i18n.t(
                    'Bilagekatalogen {root} är ingen katalog',
                    root=self.root,
                ))
        uid = _current_uid()
        if uid is not None and st.st_uid != uid:
            raise ValueError(i18n.t(
                    'Bilagekatalogen {root} ägs inte av dig och används inte',
                    root=self.root,
                ))
        if st.st_mode & 0o022:
            raise ValueError(
                i18n.t(
                    'Bilagekatalogen {root} är skrivbar för andra (rättigheter {S_IMODE:o}) och används '
                    'inte. Kör: chmod 700 {root}',
                    root=self.root,
                    S_IMODE=stat.S_IMODE(st.st_mode),
                )
            )

    def _checked_root(self, create: bool = False) -> Path:
        """Check the attachment directory (create it with 0700 if ``create``) and
        return it resolved.

        Refuses a relative path, a path through a symlink that is not the
        system's own (_is_system_symlink; /var and /tmp on macOS are allowed),
        a root that is itself a symlink, that someone else owns or that others
        can write to.
        """
        root = self.root
        if not root.is_absolute():
            raise ValueError(
                i18n.t(
                    'Bilagekatalogen {root} är en relativ sökväg — ange en absolut sökväg i '
                    'PROTONMAIL_ATTACHMENT_DIR',
                    root=root,
                )
            )
        for parent in reversed(root.parents):  # "/" first
            try:
                st = os.lstat(parent)
            except FileNotFoundError:
                break  # the rest is missing and is created below (or gives "does not exist")
            except OSError as exc:
                raise ValueError(
                    i18n.t(
                        'Bilagekatalogen {root} kan inte kontrolleras: {v}',
                        root=root,
                        v=exc.strerror or exc,
                    )
                ) from None
            if stat.S_ISLNK(st.st_mode) and not _is_system_symlink(parent, st):
                raise ValueError(
                    i18n.t(
                        'Bilagekatalogen {root} ligger under symlänken {parent} och används inte. Sätt '
                        'PROTONMAIL_ATTACHMENT_DIR till den riktiga sökvägen.',
                        root=root,
                        parent=parent,
                    )
                )
        try:
            st = os.lstat(root)
        except FileNotFoundError:
            if not create:
                raise ValueError(
                    i18n.t(
                        'Bilagekatalogen {root} finns inte. Lägg filerna som ska skickas där '
                        '(PROTONMAIL_ATTACHMENT_DIR).',
                        root=root,
                    )
                ) from None
            try:
                root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.mkdir(root, 0o700)
                os.chmod(root, 0o700)  # mkdir is affected by umask
                st = os.lstat(root)
            except OSError as exc:  # e.g. missing permission or a file in the way
                raise ValueError(
                    i18n.t(
                        'Bilagekatalogen {root} kan inte skapas: {v}',
                        root=root,
                        v=exc.strerror or exc,
                    )
                ) from None
        except OSError as exc:
            raise ValueError(
                i18n.t(
                    'Bilagekatalogen {root} kan inte kontrolleras: {v}',
                    root=root,
                    v=exc.strerror or exc,
                )
            ) from None
        self._check_root_stat(st)
        return root.resolve()

    def _open_root(self, resolved: Path) -> int:
        """Open the checked root as a directory without following a symlink and
        check the opened object again (fstat), so that the root cannot be
        swapped between the check and the write."""
        try:
            fd = os.open(resolved, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC)
        except OSError as exc:
            raise ValueError(
                i18n.t(
                    'Bilagekatalogen {root} ändrades medan den kontrollerades ({v}) — försök igen',
                    root=self.root,
                    v=exc.strerror or exc,
                )
            ) from None
        try:
            self._check_root_stat(os.fstat(fd))
        except BaseException:
            os.close(fd)
            raise
        return fd

    def save(self, filename: str | None, data: bytes, content_type: str | None = None) -> Path:
        """Save data under a sanitised file name and return the new file's path.

        Never overwrites: if the name already exists (also as a symlink),
        "name (1).ext", "name (2).ext" and so on are tried. The file is created
        with O_EXCL and O_NOFOLLOW and mode 0600, and quarantined on macOS.
        """
        root = self._checked_root(create=True)
        base = sanitize_filename(filename, content_type)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | _O_NOFOLLOW | _O_CLOEXEC
        dir_fd = self._open_root(root)
        try:
            for n in range(_MAX_COLLISIONS):
                name = base if n == 0 else _numbered(base, n)
                path = root / name
                if path.parent != root:  # cannot happen after sanitising, but still
                    raise ValueError(i18n.t('Ogiltigt filnamn för bilagan'))
                try:
                    fd = os.open(name, flags, 0o600, dir_fd=dir_fd)
                except FileExistsError:
                    continue
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                    _mark_quarantined(fh.fileno(), path)
                return path
        finally:
            os.close(dir_fd)
        raise ValueError(
            i18n.t(
                'För många filer som heter {base!r} i bilagekatalogen — städa bland dem',
                base=base,
            )
        )

    def resolve_existing(self, name: str) -> Path:
        """The resolved path to an existing regular file inside the attachment directory.

        ``name`` is a file name or a path relative to the directory, or an
        absolute path that points into it. ~ is not expanded.
        """
        return self._checked_file(name).path

    def _checked_file(self, name: str) -> _CheckedFile:
        if not name or not name.strip():
            raise ValueError(i18n.t('Tomt filnamn för bilaga'))
        if any(_is_unsafe_char(ch) for ch in name):
            raise ValueError(i18n.t(
                    'Filnamnet {name!r} innehåller kontrolltecken',
                    name=name,
                ))
        root = self._checked_root()
        candidate = Path(name)
        if not candidate.is_absolute():
            candidate = root / candidate
        try:
            resolved = candidate.resolve(strict=True)
            st = os.lstat(resolved)
        except (FileNotFoundError, NotADirectoryError):
            raise ValueError(i18n.t(
                    'Filen {name!r} finns inte i bilagekatalogen {root}',
                    name=name,
                    root=root,
                )) from None
        except (RuntimeError, OSError) as exc:  # symlink loop etc.
            raise ValueError(i18n.t(
                    'Filen {name!r} kan inte läsas: {v}',
                    name=name,
                    v=exc.strerror or exc,
                )) from None
        if resolved == root or root not in resolved.parents:
            raise ValueError(
                i18n.t(
                    '{name!r} ligger utanför bilagekatalogen {root}. Bara filer i bilagekatalogen '
                    '(PROTONMAIL_ATTACHMENT_DIR) kan skickas.',
                    name=name,
                    root=root,
                )
            )
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(i18n.t(
                    '{name!r} är inte en vanlig fil',
                    name=name,
                ))
        if st.st_nlink > 1:
            raise ValueError(
                i18n.t(
                    '{name!r} har flera hårda länkar och kan vara en fil utanför bilagekatalogen — kopiera '
                    'filen dit i stället',
                    name=name,
                )
            )
        return _CheckedFile(resolved, st, resolved.relative_to(root))


# Keynote presentations also end in .key but are zip archives
_ZIP_MAGIC = b"PK\x03\x04"


def _only_key_extension(part: str) -> bool:
    """The name is sensitive only because of the .key extension (not e.g. id_rsa.key)."""
    return part.lower().endswith(".key") and not _is_sensitive_part(part[:-4])


def _sensitive_reason(name: str, checked: _CheckedFile) -> str | None:
    """Why the file looks secret, from the name that was given and the
    resolved path inside the attachment directory; None if nothing matches.

    The file name (last component) may end in .key if the file starts as a
    zip archive (PK\\x03\\x04), like a Keynote presentation. The content is
    still checked for private keys when the file is read.
    """
    given = Path(name)
    given_parts = [given.name] if given.is_absolute() else list(given.parts)
    candidates = [
        *((part, i == len(checked.relative.parts) - 1) for i, part in enumerate(checked.relative.parts)),
        *((part, i == len(given_parts) - 1) for i, part in enumerate(given_parts)),
    ]
    is_zip: bool | None = None
    for part, is_file_name in candidates:
        if not _is_sensitive_part(part):
            continue
        if is_file_name and _only_key_extension(part):
            if is_zip is None:
                is_zip = _read_checked(name, checked, len(_ZIP_MAGIC)) == _ZIP_MAGIC
            if is_zip:
                continue
        return f"namnet {part!r}"
    return None


def _identity(st: os.stat_result) -> tuple[int, ...]:
    """What tells a file apart from another that has taken its place.

    st_dev/st_ino is not enough: ext4 and overlayfs (Linux, Docker, GitHub
    Actions) often reuse the inode number at once when a file is removed and a
    new one created. Size, mtime and ctime (which the user cannot set) then
    reveal the swap.
    """
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _read_checked(name: str, checked: _CheckedFile, limit: int) -> bytes:
    """Read at most ``limit`` bytes from the file that was checked — and only that one.

    O_NOFOLLOW means a file that was swapped for a symlink is not opened, and
    the file's identity (_identity) is compared so that another file (or a
    directory on the way that was swapped for a symlink) is detected.
    O_NONBLOCK means a FIFO does not hang.
    """
    changed = ValueError(f"{name!r} ändrades medan den kontrollerades och skickas inte")
    try:
        fd = os.open(checked.path, os.O_RDONLY | _O_NOFOLLOW | _O_NONBLOCK | _O_CLOEXEC)
    except OSError:
        raise changed from None
    with os.fdopen(fd, "rb") as fh:
        st = os.fstat(fh.fileno())
        if (
            not stat.S_ISREG(st.st_mode)
            or st.st_nlink != 1
            or _identity(st) != _identity(checked.stat)
        ):
            raise changed
        return fh.read(limit)


def _guess_type(name: str) -> tuple[str, str]:
    ctype, encoding = mimetypes.guess_type(name, strict=False)
    if ctype is None or encoding is not None or "/" not in ctype:
        # Unknown type, or compressed (a.tar.gz is not application/x-tar)
        return "application", "octet-stream"
    maintype, subtype = ctype.split("/", 1)
    return maintype, subtype


def load_for_sending(
    names: Sequence[str] | None, store: AttachmentStore | None = None
) -> list[EmailMessage]:
    """Read files from the attachment directory and turn them into MIME attachments.

    At most MAX_SEND_FILES files and MAX_SEND_BYTES bytes together. The type is
    guessed from the file extension; the file name (last component) is RFC
    2231-encoded in Content-Disposition if it is not ASCII. Everything is
    checked before anything is sent, so an error means no email has gone out.
    """
    if not names:
        return []
    if len(names) > MAX_SEND_FILES:
        raise ValueError(i18n.t(
                'För många bilagor ({len}) — högst {MAX_SEND_FILES} per mejl',
                len=len(names),
                MAX_SEND_FILES=MAX_SEND_FILES,
            ))
    store = store or get_store()
    checked = [store._checked_file(name) for name in names]
    for name, item in zip(names, checked):
        reason = _sensitive_reason(name, item)
        if reason:
            raise _refuse_secret(name, reason)
    total = sum(item.stat.st_size for item in checked)
    if total > MAX_SEND_BYTES:
        raise ValueError(
            i18n.t(
                'Bilagorna är tillsammans {total} byte — högst {MAX_SEND_BYTES} byte (25 MB) per mejl',
                total=total,
                MAX_SEND_BYTES=MAX_SEND_BYTES,
            )
        )
    parts: list[EmailMessage] = []
    remaining = MAX_SEND_BYTES
    for name, item in zip(names, checked):
        data = _read_checked(name, item, remaining + 1)  # the file may have grown
        remaining -= len(data)
        if remaining < 0:
            raise ValueError(i18n.t(
                    'Bilagorna är tillsammans över {MAX_SEND_BYTES} byte (25 MB)',
                    MAX_SEND_BYTES=MAX_SEND_BYTES,
                ))
        if _PRIVATE_KEY_RE.search(data):
            raise _refuse_secret(name, i18n.t('innehållet är en privat nyckel'))
        maintype, subtype = _guess_type(item.path.name)
        part = EmailMessage(policy=email.policy.SMTP)
        part.set_content(
            data, maintype=maintype, subtype=subtype,
            disposition="attachment", filename=item.path.name,
        )
        parts.append(part)
    return parts


def prepare_attachment_dir(settings: Settings) -> None:
    """Create and check the attachment directory when the server starts.

    If the directory were only created at the first save, an unpacked zip
    could put a symlink with the same name in ~/Downloads first. Never
    raises: an error is logged as a warning, the server starts anyway and the
    attachment tools give the same error when they are used.
    """
    store = AttachmentStore.from_settings(settings)
    try:
        path = store._checked_root(create=True)
    except ValueError as exc:
        logger.warning("%s", exc)
        return
    logger.info("Bilagekatalog: %s", path)


def get_store() -> AttachmentStore:
    """The attachment directory per the settings (PROTONMAIL_ATTACHMENT_DIR)."""
    from .config import get_settings

    return AttachmentStore.from_settings(get_settings())
