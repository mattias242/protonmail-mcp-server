import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import idna
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# <repo>/src/protonmail_mcp/config.py → <repo>/.env. Also read when the server
# is started from another directory (e.g. uv run --project <repo>).
PROJECT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


# A domain after normalisation: punycode labels, at least two, no empty labels
_DOMAIN_RE = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(?:\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")
_LOCAL_RE = re.compile(r'^[^@\s<>,"]+$')


def idna_domain(domain: str) -> str:
    """A domain with non-ASCII characters as punycode, per IDNA2008 (UTS #46).

    Python's "idna" codec follows IDNA2003 and rewrites ß to ss and ς to σ,
    but straße.de and strasse.de are different registered domains. Here UTS
    #46 is used without transitional mapping (transitional=False), as browsers
    and the registries (DENIC, .gr) do. The same function is used for the
    allow-list and for RCPT TO, so that they always give the same domain.
    UnicodeError (idna.IDNAError) for an invalid domain.
    """
    return idna.encode(domain, uts46=True, transitional=False).decode("ascii")


def normalize_domain(domain: str) -> str | None:
    """The domain in lower case and as punycode, or None if it is invalid."""
    value = domain.strip().lower()
    if not value.isascii():
        try:
            value = idna_domain(value)
        except UnicodeError:
            return None
    return value if _DOMAIN_RE.match(value) else None


@lru_cache(maxsize=8)
def parse_allowed_recipients(raw: str) -> tuple[tuple[str, str], ...]:
    """Parse PROTONMAIL_ALLOWED_RECIPIENTS into (local part, domain) pairs.

    A domain entry (@example.com) gets an empty local part. The domain is
    normalised to lower case and punycode; the local part is kept exactly.
    ValueError for an entry that is neither an address nor a domain.
    """
    rules: list[tuple[str, str]] = []
    for entry in (part.strip() for part in raw.split(",")):
        if not entry:
            continue
        local, at, domain = entry.rpartition("@")
        normalized = normalize_domain(domain) if at else None
        if normalized is None or (local and not _LOCAL_RE.match(local)) or (not local and not entry.startswith("@")):
            raise ValueError(
                f"Ogiltig post i PROTONMAIL_ALLOWED_RECIPIENTS: {entry!r}. Ange adresser "
                "(anna@exempel.se) och/eller domäner (@exempel.se), åtskilda med kommatecken."
            )
        rules.append((local, normalized))
    return tuple(rules)


# Every watched mailbox is its own IMAP connection to Bridge
MAX_WATCH_MAILBOXES = 5
# The same rule as imap_client._validate_mailbox (not imported from there:
# imap_client imports config): no control characters or lone surrogates
_WATCH_MAILBOX_RE = re.compile(r'[^\x00-\x1F\x7F\uD800-\uDFFF]{1,255}')


@lru_cache(maxsize=8)
def parse_watch_mailboxes(raw: str) -> tuple[str, ...]:
    """Parse PROTONMAIL_WATCH_MAILBOXES into a list of unique mailbox names.

    Comma-separated; whitespace around the names is removed. INBOX is compared
    case-insensitively (RFC 3501) and always written "INBOX"; other names are
    kept exactly. ValueError for an invalid name, an empty list or more than
    MAX_WATCH_MAILBOXES mailboxes.
    """
    names: list[str] = []
    for entry in (part.strip() for part in raw.split(",")):
        if not entry:
            continue
        if not _WATCH_MAILBOX_RE.fullmatch(entry):
            raise ValueError(f"Ogiltigt mappnamn i PROTONMAIL_WATCH_MAILBOXES: {entry!r}")
        if entry.upper() == "INBOX":
            entry = "INBOX"
        if entry not in names:
            names.append(entry)
    if not names:
        raise ValueError(
            "PROTONMAIL_WATCH_MAILBOXES måste innehålla minst en mapp. Stäng av "
            "bevakningen med PROTONMAIL_WATCH_ENABLED=false i stället."
        )
    if len(names) > MAX_WATCH_MAILBOXES:
        raise ValueError(
            f"PROTONMAIL_WATCH_MAILBOXES får innehålla högst {MAX_WATCH_MAILBOXES} mappar "
            f"(fick {len(names)}): varje mapp är en egen anslutning till Bridge."
        )
    return tuple(names)


class Settings(BaseSettings):
    imap_host: str = "127.0.0.1"
    imap_port: int = 1143
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1026
    # Seconds per IMAP command. aioimaplib defaults to 10 s, but a SEARCH in
    # All Mail takes 5–9 s against Bridge on an account with ~30,000 emails.
    imap_timeout: float = Field(default=30.0, gt=0)
    username: str
    password: str
    verify_ssl: bool = False
    smtp_ca_cert: str | None = None
    # All file access for attachments (get_attachment, the attachments
    # parameter) is limited to this directory. It is created with mode 0700
    # when the server starts. Must be absolute (or start with ~): Claude
    # Desktop often starts the server with the working directory /.
    attachment_dir: Path = Field(default=Path("~/Downloads/protonmail-mcp"), validate_default=True)
    # The largest attachment that get_attachment returns directly (save=False), in bytes
    attachment_max_inline_bytes: int = Field(default=1024 * 1024, gt=0)

    # --- Limits on what the server (and so an LLM) may do ---
    # Checked centrally (policy.py): in the IMAP client's write functions,
    # in the SMTP client's delivery and in the MCP server before every tool.
    # Every refusal is an error that reaches the client; nothing is sent to Bridge.
    #
    # PROTONMAIL_READ_ONLY=true: everything that changes the account is refused —
    # moving, deleting, read/unread, star, labels, folders, drafts and sending.
    # Reading tools work as usual. Default: false.
    read_only: bool = False
    # PROTONMAIL_SEND_MODE:
    #   "send" (default) — as before: the tools may send.
    #   "draft_only" — send_email, reply_to_email, forward_email and send_draft
    #       are refused; drafts (create_draft, create_reply_draft,
    #       create_forward_draft, update_draft) are fine, so that the user
    #       reviews and sends from Proton.
    #   "disabled" — the drafts are refused too.
    send_mode: Literal["send", "draft_only", "disabled"] = "send"
    # PROTONMAIL_ALLOW_DESTRUCTIVE=false: everything that moves, deletes,
    # renames or replaces something is refused — move_email, delete_email (also
    # permanent), delete_folder, rename_folder, remove_label and update_draft
    # (which puts the previous version in Trash). Reading, read/unread, star,
    # add_label, create_folder, new drafts and (per SEND_MODE) sending work.
    # Together with SEND_MODE=draft_only: read and write drafts, but neither
    # send nor destroy. Default: true.
    allow_destructive: bool = True
    # PROTONMAIL_ALLOWED_RECIPIENTS: comma-separated list of addresses
    # (anna@example.com) and/or domains (@example.com). When it is set, EVERY
    # recipient of a send (To, Cc and Bcc, also in send_draft and forwards)
    # must match an entry, otherwise the whole send is refused and the error
    # says which addresses are not allowed. The domain is compared
    # case-insensitively and as punycode (exämple.se = xn--exmple-cua.se); a
    # domain entry only covers that domain, not subdomains. The part before @
    # in an address entry is compared exactly. Empty (default) = all recipients allowed.
    allowed_recipients: str = ""
    # PROTONMAIL_MAX_RECIPIENTS: at most this many (unique) recipients per send,
    # To, Cc and Bcc together. The same address (whatever the case) is counted
    # and gets the email once. 0 = no limit. Default: 50. Whatever the limit,
    # more than 1000 address entries are refused (smtp_client.MAX_RECIPIENT_ENTRIES).
    max_recipients: int = Field(default=50, ge=0)
    # PROTONMAIL_MAX_SENDS_PER_HOUR: at most this many sends in a sliding hour
    # (counted in memory, reset when the server restarts). The error says when
    # the next send is possible. Refused sends are not counted; a send that
    # reached Bridge is counted even if it failed. 0 = no limit. Default: 30.
    max_sends_per_hour: int = Field(default=30, ge=0)
    # PROTONMAIL_AUDIT_LOG: a file that the audit log (audit.py) is also written
    # to, one JSON line per send and per writing IMAP operation (time, tool,
    # action, mailbox, UIDs, recipient addresses, Message-ID, result — never
    # subject, body, attachments or password). The lines are always logged at
    # INFO to stderr; with this set also to the file, which is created with
    # mode 0600 and never written through a symlink. Absolute path (or ~).
    # Default: no file.
    audit_log: Path | None = None

    # PROTONMAIL_LANGUAGE: the language of what the client shows the human —
    # the tools' titles and descriptions, the parameter descriptions and the
    # prompts' and resources' titles (i18n.py, the catalogue in i18n_en.py) —
    # and of the server instructions, the prompts' text and error messages.
    # "sv" (default) or "en". The names of tools, parameters and prompts never
    # change. The tool responses and the errors in this file are still Swedish.
    language: Literal["sv", "en"] = "sv"

    # --- Watching for new mail (imap_idle.py) ---
    # PROTONMAIL_WATCH_ENABLED: watch the mailboxes with IMAP IDLE on separate
    # connections to Bridge (one per mailbox, never the tools' shared one), so
    # that check_new_emails and wait_for_new_email see new mail at once. When
    # it is off the tools ask Bridge instead. Default: true.
    watch_enabled: bool = True
    # PROTONMAIL_WATCH_MAILBOXES: comma-separated mailboxes to watch, at most
    # MAX_WATCH_MAILBOXES (5). Default: INBOX.
    watch_mailboxes: str = "INBOX"

    # --- HTTP mode (protonmail-mcp --http, http_server.py) ---
    # Only for clients that cannot start a local program (Perplexity), behind
    # Cloudflare Tunnel and Cloudflare Access. Without --http none of this is
    # used; stdio is the default.
    # PROTONMAIL_HTTP_TOKEN: the API key every request must carry, as
    # "Authorization: Bearer <key>" or "X-API-Key: <key>". Required in HTTP
    # mode, at least 32 characters; without it the server does not start.
    http_token: SecretStr | None = None
    # PROTONMAIL_HTTP_HOST: the address the server listens on. Default: 127.0.0.1
    # (this computer only; Cloudflare Tunnel connects locally).
    http_host: str = "127.0.0.1"
    # PROTONMAIL_HTTP_PORT: porten. Standard: 8765.
    http_port: int = Field(default=8765, ge=1, le=65535)
    # PROTONMAIL_HTTP_ALLOWED_HOSTS: comma-separated public host names
    # (protonmail-mcp.example.com) that the Host header may have besides
    # localhost. Other host names are refused (DNS rebinding protection). Default: none.
    http_allowed_hosts: str = ""

    model_config = SettingsConfigDict(
        env_prefix="PROTONMAIL_",
        # Later files win: a .env in the working directory takes precedence over the project root's
        env_file=(PROJECT_ENV_FILE, ".env"),
        # Otherwise pydantic writes input_value={'password': ...} in the error,
        # and lifespan logs it to stderr (which Claude Desktop keeps).
        hide_input_in_errors=True,
    )

    @field_validator("send_mode", "language", mode="before")
    @classmethod
    def _normalize_send_mode(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("allowed_recipients", mode="after")
    @classmethod
    def _check_allowed_recipients(cls, value: str) -> str:
        parse_allowed_recipients(value)  # ValueError for a mistyped entry
        return value

    @field_validator("watch_mailboxes", mode="after")
    @classmethod
    def _check_watch_mailboxes(cls, value: str) -> str:
        parse_watch_mailboxes(value)  # ValueError for a mistyped list
        return value

    @property
    def watch_mailbox_list(self) -> list[str]:
        """De bevakade mapparna (PROTONMAIL_WATCH_MAILBOXES), tolkade."""
        return list(parse_watch_mailboxes(self.watch_mailboxes))

    @field_validator("audit_log", mode="after")
    @classmethod
    def _check_audit_log(cls, value: Path | None) -> Path | None:
        if value is None:
            return None
        value = value.expanduser()
        if not value.is_absolute():
            raise ValueError("PROTONMAIL_AUDIT_LOG måste vara en absolut sökväg (eller börja med ~)")
        return value

    @field_validator("attachment_dir", mode="after")
    @classmethod
    def _expand_home(cls, value: Path) -> Path:
        value = value.expanduser()
        if not value.is_absolute():
            raise ValueError(
                "PROTONMAIL_ATTACHMENT_DIR måste vara en absolut sökväg (eller börja med ~)"
            )
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
