"""Shared error handling for all tools.

The tools raise internal exceptions (ValueError with a Swedish text, but also
ConnectionError, timeouts, aioimaplib and aiosmtplib errors). Without wrapping,
the model gets the text "Error executing tool x: <str(exc)>", which for
connection errors is often empty or cryptic ("[Errno 61] Connect call failed").
Here the exceptions are turned into errors that say what the model or the user
can do. Stack traces are never sent to the client; unexpected errors are
logged with a stack trace to stderr (stdout is the MCP protocol). The password
is removed from everything that is returned or logged.
"""
import functools
import logging
import socket
import traceback
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote, quote_plus

import aioimaplib
import aiosmtplib
from .._sdk import ToolError

from .. import config, i18n
from ..imap_client import IMAPAuthenticationError
from ..smtp_client import SMTPPartialDeliveryError

logger = logging.getLogger(__name__)

_MAX_DETAIL_CHARS = 300

_CONNECTION_ERRORS: tuple[type[BaseException], ...] = (
    ConnectionError,  # also aiosmtplib.SMTPConnectError and SMTPServerDisconnected
    TimeoutError,  # also aiosmtplib.SMTPTimeoutError
    aioimaplib.AioImapException,  # Abort, CommandTimeout, IncompleteRead …
    socket.gaierror,  # the host name cannot be resolved
)

_UNREACHABLE_PREFIX = "Kan inte nå ProtonMail Bridge"
_UNREACHABLE_ADVICE = (
    "Starta Bridge-appen och kontrollera att kontot är inloggat där, samt "
    "PROTONMAIL_IMAP_HOST/PROTONMAIL_IMAP_PORT och PROTONMAIL_SMTP_HOST/"
    "PROTONMAIL_SMTP_PORT. Försök sedan igen."
)
_MAYBE_SENT = (
    " Det är okänt om mejlet hann skickas, så det kan ha skickats: kontrollera "
    "Sent (list_emails(mailbox=\"Sent\")) innan du försöker igen."
)
_AUTH = (
    "Inloggningen mot ProtonMail Bridge misslyckades{detail}. Kontrollera "
    "PROTONMAIL_USERNAME och att PROTONMAIL_PASSWORD är Bridge-lösenordet som "
    "Bridge-appen visar för kontot (inte lösenordet till Proton-kontot), och att "
    "kontot är inloggat i Bridge. Ett nytt försök hjälper inte förrän det är rättat."
)


def _password() -> str:
    try:
        password = config.get_settings().password
    except Exception:  # no configuration (e.g. in tests): nothing to hide
        return ""
    return password if isinstance(password, str) else ""


def _password_forms(password: str) -> list[str]:
    """The forms the password can take in an error text, longest first: as it
    is, URL-encoded (e.g. in a URL with credentials) and with the whitespace
    collapsed (as _detail and _smtp_reply do)."""
    forms = {
        password,
        quote(password, safe=""),
        quote(password),
        quote_plus(password),
        " ".join(password.split()),
    }
    return sorted((f for f in forms if f), key=len, reverse=True)


def _scrub(text: str) -> str:
    password = _password()
    if not password:
        return text
    for form in _password_forms(password):
        text = text.replace(form, "***")
    return text


def _one_line(text: str) -> str:
    """The text on one line, masked both before and after the whitespace is collapsed."""
    return _scrub(" ".join(_scrub(text).split()))


def _detail(exc: BaseException) -> str:
    """The exception's text on one line, or the type name if the text is empty.

    The password is masked before truncation, so that no beginning of it remains.
    """
    text = _one_line(str(exc)) or type(exc).__name__
    if len(text) > _MAX_DETAIL_CHARS:
        text = text[:_MAX_DETAIL_CHARS] + " …"
    return text


def _smtp_reply(exc: aiosmtplib.SMTPResponseException) -> str:
    return _one_line(f"{exc.code} {exc.message}")


def _partial_delivery(exc: SMTPPartialDeliveryError) -> str:
    refused = "; ".join(
        f"{addr} ({code} {_one_line(str(text))})" for addr, (code, text) in exc.refused.items()
    )
    return i18n.t(
        "Mejlet skickades bara delvis. Fick mejlet: {delivered}. "
        "Fick det INTE (servern vägrade): {refused}. Skicka inte om till alla — de "
        "som redan fått mejlet får det då två gånger. Skicka vid behov ett nytt mejl "
        "bara till dem som inte fick det, efter att adresserna rättats.",
        delivered=", ".join(exc.delivered),
        refused=refused,
    )


def _unexpected(exc: BaseException, tool_name: str) -> str:
    stack = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    logger.error("Oväntat fel i verktyget %s:\n%s", tool_name, _scrub(stack))
    return i18n.t(
        "Oväntat fel i {tool_name} ({error_type}). Detaljerna är loggade i "
        "serverns logg (stderr). Upprepa inte samma anrop; be användaren titta i "
        "loggen eller försök med andra argument.",
        tool_name=tool_name,
        error_type=type(exc).__name__,
    )


def describe_error(exc: BaseException, *, tool_name: str, open_world: bool) -> str:
    """The error message the model gets for an exception from a tool.

    open_world: the tool sends email; on an interruption we then do not know
    whether the email got away, and that must be said.
    """
    if isinstance(exc, ToolError):
        return _scrub(str(exc))
    if isinstance(exc, SMTPPartialDeliveryError):
        return _scrub(_partial_delivery(exc))
    if isinstance(exc, IMAPAuthenticationError):
        return i18n.t(_AUTH, detail="")
    if isinstance(exc, aiosmtplib.SMTPAuthenticationError):
        return _scrub(i18n.t(_AUTH, detail=i18n.t(" (SMTP svarade {reply})", reply=_smtp_reply(exc))))
    if isinstance(exc, aiosmtplib.SMTPRecipientsRefused):
        refused = "; ".join(
            f"{e.recipient} ({_smtp_reply(e)})" for e in exc.recipients
        )
        return _scrub(
            i18n.t(
                "Servern vägrade alla mottagare: {refused}. Inget mejl skickades. "
                "Rätta adresserna och försök igen.",
                refused=refused,
            )
        )
    if isinstance(exc, aiosmtplib.SMTPResponseException):
        return _scrub(
            i18n.t("ProtonMail Bridge vägrade skicka mejlet ({reply}). Inget mejl skickades.", reply=_smtp_reply(exc))
        )
    if isinstance(exc, _CONNECTION_ERRORS):
        detail = _detail(exc)
        advice = i18n.t(_UNREACHABLE_ADVICE)
        if detail.startswith(i18n.t(_UNREACHABLE_PREFIX)):
            # imap_client has already worded it (with host and port), in the same language
            text = f"{detail}. {advice}"
        else:
            text = i18n.t(
                "{prefix} ({detail}) — körs Bridge? {advice}",
                prefix=i18n.t(_UNREACHABLE_PREFIX),
                detail=detail,
                advice=advice,
            )
        if open_world:
            text += i18n.t(_MAYBE_SENT)
        return _scrub(text)
    if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError):
        # The tools' own errors: already worded for the model
        return _scrub(str(exc))
    return _unexpected(exc, tool_name)


def with_error_messages(
    fn: Callable[..., Awaitable[Any]], tool_name: str, *, open_world: bool
) -> Callable[..., Awaitable[Any]]:
    """Wrap a tool so that exceptions become ToolError with the describe_error text.

    Signature, docstring and annotations are kept (functools.wraps), so that
    the SDK builds the same schema as for the wrapped function.
    CancelledError (BaseException) is passed through untouched.
    """

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except Exception as exc:
            message = describe_error(exc, tool_name=tool_name, open_world=open_world)
            raise ToolError(message) from exc

    wrapper._error_messages = True  # type: ignore[attr-defined]
    return wrapper
