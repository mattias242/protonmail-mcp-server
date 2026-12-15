"""Subscriptions to resources (resources/subscribe and notifications/resources/updated).

The client subscribes to a resource URI (see resources.py); when the resource
changes, the server calls notify_resource_updated(uri), and every session that
subscribes to it gets the notification.

When notifications are sent:
- New emails in a watched mailbox (PROTONMAIL_WATCH_MAILBOXES, default INBOX):
  the watcher (imap_idle.py) notifies mailbox://mailbox.
- After a successful write tool in this server: TOOL_CHANGES says which
  resources each tool changes (source mailbox, target mailbox, the email, the
  mailbox list, Drafts, Sent, Trash). The hook is in the tool wrapper
  (tools/__init__.py, notify_after) and sends in the background (notify_soon),
  so that the tool response never waits for the notifications.
Changes that other clients make (the Proton app, the web, another IMAP client)
only show as new emails in watched mailboxes; flags, moves and folder changes
from outside give no notification. A subscription is still accepted on every
valid resource, since the server's own tools can change each of them. URIs are
compared in canonical form (resources.canonical_uri), so "mailbox://Folders/A/B"
and "mailbox://Folders%2FA%2FB" are the same resource. The notification is sent
with the URI the session itself subscribed with, so that the client recognises it.

The SDK gives every incoming message a session object of its own; all that
belong to the same connection (Connection) count as one session, and the first
is used for the notifications. A session is forgotten when the connection closes
(via the connection's exit stack), when a notification to it shows that the
connection is closed, and when MAX_CONSECUTIVE_TIMEOUTS notifications in a row
have taken longer than SEND_TIMEOUT_SECONDS (a client that stopped reading would
otherwise make every new notification wait out the whole time limit, forever).
A successful notification resets the count. The notifications are sent in
parallel with a time limit per session: an error or a hanging session does not
stop the others.

The subscriptions apply to clients on protocols before 2026-07-28
(resources/subscribe). The SDK advertises resources.subscribe=True when
register() has installed the handler. The protocol's subscriptions/listen
(2026-07-28) is not supported yet: such clients get no resource notifications.
"""
import asyncio
import inspect
import logging
from collections.abc import Callable
from typing import Any

import anyio
from ._sdk import EmptyResult, SubscribeRequestParams, UnsubscribeRequestParams
from .resources import MAILBOXES_URI, canonical_uri, email_uri, mailbox_uri

logger = logging.getLogger(__name__)

# Time limit for one notification to one session
SEND_TIMEOUT_SECONDS = 5.0
# This many time-outs in a row before the session's subscriptions are removed
MAX_CONSECUTIVE_TIMEOUTS = 3


class SubscriptionRegistry:
    """Which sessions subscribe to which resources."""

    def __init__(self) -> None:
        # canonical URI → session → the URI the session subscribed with
        self._subscriptions: dict[str, dict[Any, str]] = {}
        self._hooked: set[int] = set()
        # id(connection) → the session that stands for the connection in the registry
        self._by_connection: dict[int, Any] = {}
        # id(session) → number of notifications in a row that did not get through in time
        self._timeouts: dict[int, int] = {}

    def subscribe(self, session: Any, uri: str) -> None:
        """Add a subscription. ValueError if the URI is not one of the server's resources."""
        key = canonical_uri(uri)
        session = self._representative(session)
        self._subscriptions.setdefault(key, {})[session] = uri
        self._forget_on_exit(session)

    def unsubscribe(self, session: Any, uri: str) -> None:
        """Remove a subscription (nothing happens if it does not exist)."""
        try:
            key = canonical_uri(uri)
        except ValueError:
            key = uri
        session = self._by_connection.get(id(_connection(session)), session)
        subscribers = self._subscriptions.get(key)
        if subscribers is not None:
            subscribers.pop(session, None)
            if not subscribers:
                del self._subscriptions[key]

    def forget(self, session: Any) -> None:
        """Remove every subscription for a session (e.g. when it has closed)."""
        for key in list(self._subscriptions):
            subscribers = self._subscriptions[key]
            subscribers.pop(session, None)
            if not subscribers:
                del self._subscriptions[key]
        self._hooked.discard(id(session))
        self._timeouts.pop(id(session), None)
        self._by_connection.pop(id(_connection(session)), None)

    def record_timeout(self, session: Any) -> bool:
        """Count one time-out in a row; forget the session at MAX_CONSECUTIVE_TIMEOUTS.

        True if the session was forgotten.
        """
        count = self._timeouts.get(id(session), 0) + 1
        if count >= MAX_CONSECUTIVE_TIMEOUTS:
            self.forget(session)
            return True
        self._timeouts[id(session)] = count
        return False

    def record_success(self, session: Any) -> None:
        """A notification got through: reset the count of time-outs in a row."""
        self._timeouts.pop(id(session), None)

    def subscribers(self, uri: str) -> list[tuple[Any, str]]:
        """(session, subscribed URI) for everyone subscribing to uri."""
        try:
            key = canonical_uri(uri)
        except ValueError:
            key = uri
        return list(self._subscriptions.get(key, {}).items())

    def sessions(self) -> list[Any]:
        """Every session with at least one subscription."""
        seen: dict[int, Any] = {}
        for subscribers in self._subscriptions.values():
            for session in subscribers:
                seen.setdefault(id(session), session)
        return list(seen.values())

    def clear(self) -> None:
        self._subscriptions.clear()
        self._hooked.clear()
        self._timeouts.clear()
        self._by_connection.clear()

    def _representative(self, session: Any) -> Any:
        """The session that stands for session's connection (the first one seen)."""
        return self._by_connection.setdefault(id(_connection(session)), session)

    def _forget_on_exit(self, session: Any) -> None:
        # The connection (Connection) closes its exit stack when the client
        # disconnects. If it is missing, the session is instead cleaned up after
        # too many notifications in a row that do not get through.
        if id(session) in self._hooked:
            return
        exit_stack = getattr(_connection(session), "exit_stack", None)
        if exit_stack is None:
            return
        exit_stack.callback(self.forget, session)
        self._hooked.add(id(session))


def _connection(session: Any) -> Any:
    """The connection the session object belongs to (the SDK's private _connection).

    Without it (e.g. a stand-in in tests) the object itself counts as the connection.
    """
    return getattr(session, "_connection", session)


registry = SubscriptionRegistry()


async def _send(session: Any, uri: str) -> None:
    try:
        with anyio.fail_after(SEND_TIMEOUT_SECONDS):
            await session.send_resource_updated(uri)
    except (anyio.BrokenResourceError, anyio.ClosedResourceError, anyio.EndOfStream):
        logger.info("Sessionen är stängd; prenumerationerna tas bort (%s)", uri)
        registry.forget(session)
    except TimeoutError:
        if registry.record_timeout(session):
            logger.warning(
                "Notisen om %s hann inte skickas inom %s s, %s gånger i rad; sessionen "
                "verkar ha slutat läsa och dess prenumerationer tas bort",
                uri, SEND_TIMEOUT_SECONDS, MAX_CONSECUTIVE_TIMEOUTS,
            )
        else:
            logger.warning("Notisen om %s hann inte skickas inom %s s", uri, SEND_TIMEOUT_SECONDS)
    except Exception as exc:  # noqa: BLE001 — one session must not stop the others
        logger.warning("Notisen om %s kunde inte skickas: %s", uri, exc)
    else:
        registry.record_success(session)


async def notify_resource_updated(uri: str) -> None:
    """Send notifications/resources/updated to everyone subscribing to uri.

    uri can be given in any form (e.g. resources.mailbox_uri(mailbox)); each
    session gets the notification with the URI it subscribed with. Never raises
    for errors in a single session.
    """
    targets = registry.subscribers(uri)
    if not targets:
        return
    async with anyio.create_task_group() as tg:
        for session, subscribed_uri in targets:
            tg.start_soon(_send, session, subscribed_uri)


# --- Notiser efter serverns egna skrivverktyg ------------------------------

# Bridge's special mailboxes that the tools write to (like imap_drafts/imap_client)
_DRAFTS = "Drafts"
_SENT = "Sent"
_TRASH = "Trash"


def _changed_uids(arguments: dict, result: Any) -> list[str]:
    """The UIDs that actually changed: the ok list for a list, otherwise the UID."""
    if isinstance(arguments.get("uid"), list):
        if isinstance(result, dict):
            return [str(u) for u in result.get("ok") or []]
        return []
    uid = arguments.get("uid")
    return [] if uid is None else [str(uid)]


def _mailbox_and_emails(arguments: dict, result: Any) -> list[str]:
    uids = _changed_uids(arguments, result)
    if not uids:
        return []
    mailbox = arguments.get("mailbox")
    return [mailbox_uri(mailbox), *(email_uri(mailbox, uid) for uid in uids)]


def _labels(arguments: dict, result: Any) -> list[str]:
    changed = _mailbox_and_emails(arguments, result)
    return [*changed, mailbox_uri(arguments.get("label"))] if changed else []


def _move(arguments: dict, result: Any) -> list[str]:
    changed = _mailbox_and_emails(arguments, result)
    return [*changed, mailbox_uri(arguments.get("target_mailbox"))] if changed else []


def _delete(arguments: dict, result: Any) -> list[str]:
    changed = _mailbox_and_emails(arguments, result)
    if changed and not arguments.get("permanent"):
        changed.append(mailbox_uri(_TRASH))
    return changed


def _folder(arguments: dict, result: Any) -> list[str]:
    return [MAILBOXES_URI, mailbox_uri(arguments.get("name"))]


def _rename(arguments: dict, result: Any) -> list[str]:
    return [MAILBOXES_URI, mailbox_uri(arguments.get("old_name")), mailbox_uri(arguments.get("new_name"))]


def _new_draft(arguments: dict, result: Any) -> list[str]:
    return [mailbox_uri(_DRAFTS)]


def _update_draft(arguments: dict, result: Any) -> list[str]:
    # The old draft is moved to Trash and a new one is saved in Drafts
    return [mailbox_uri(_DRAFTS), email_uri(_DRAFTS, arguments.get("uid")), mailbox_uri(_TRASH)]


def _send_draft(arguments: dict, result: Any) -> list[str]:
    return [mailbox_uri(_DRAFTS), email_uri(_DRAFTS, arguments.get("uid")), mailbox_uri(_SENT)]


def _sent(arguments: dict, result: Any) -> list[str]:
    return [mailbox_uri(_SENT)]  # Bridge puts the sent email in Sent


# Write tool → which resources a successful call changes. A new write tool must
# be added here or in TOOLS_WITHOUT_MAILBOX_CHANGES (test_efterfix_resurser_verktygsnotiser).
TOOL_CHANGES: dict[str, Callable[[dict, Any], list[str]]] = {
    "mark_email_read": _mailbox_and_emails,
    "mark_email_unread": _mailbox_and_emails,
    "flag_email": _mailbox_and_emails,
    "unflag_email": _mailbox_and_emails,
    "add_label": _labels,
    "remove_label": _labels,
    "move_email": _move,
    "delete_email": _delete,
    "create_folder": _folder,
    "delete_folder": _folder,
    "rename_folder": _rename,
    "create_draft": _new_draft,
    "create_reply_draft": _new_draft,
    "create_forward_draft": _new_draft,
    "update_draft": _update_draft,
    "send_draft": _send_draft,
    "send_email": _sent,
    "reply_to_email": _sent,
    "forward_email": _sent,
}

# Write tools that change nothing in the mailbox (get_attachment saves a file)
TOOLS_WITHOUT_MAILBOX_CHANGES = frozenset({"get_attachment"})


def changed_uris(tool_name: str, arguments: dict, result: Any) -> list[str]:
    """The resources that a successful call of tool_name changed (without duplicates).

    arguments are the tool's arguments after validation. With a list of UIDs
    only those that succeeded (result["ok"]) count. An invalid name is skipped
    instead of raising.
    """
    rule = TOOL_CHANGES.get(tool_name)
    if rule is None or result is False:
        return []
    try:
        uris = rule(arguments, result)
    except Exception:  # noqa: BLE001 — e.g. a missing mailbox name
        uris = [MAILBOXES_URI] if rule in (_folder, _rename) else []
    out: list[str] = []
    for uri in uris:
        if uri not in out:
            out.append(uri)
    return out


# Notifications sent in the background (keep references so that they are not cleaned up)
_pending: set[asyncio.Task] = set()


async def _notify_all(uris: list[str]) -> None:
    try:
        async with anyio.create_task_group() as tg:
            for uri in uris:
                tg.start_soon(notify_resource_updated, uri)
    except Exception as exc:  # noqa: BLE001 — a background notification must never crash anything
        logger.warning("Notiserna om %s kunde inte skickas: %s", ", ".join(uris), exc)


def notify_soon(uris: list[str]) -> None:
    """Send notifications about uris in the background, without waiting (fire-and-forget).

    Does nothing if no one subscribes to any of them. Must be called in the
    server's event loop (e.g. from a tool).
    """
    wanted = [uri for uri in uris if registry.subscribers(uri)]
    if not wanted:
        return
    task = asyncio.get_running_loop().create_task(_notify_all(wanted))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def wait_for_pending_notices() -> None:
    """Wait until the background notifications have been sent (for tests and shutdown).

    A task can be done before its done callback (which removes it from
    _pending) has run; it counts as done anyway, otherwise the loop spins
    without yielding to the event loop.
    """
    while True:
        _pending.difference_update([task for task in _pending if task.done()])
        if not _pending:
            return
        await asyncio.gather(*list(_pending), return_exceptions=True)


def notify_after_tool(tool_name: str, fn: Callable, args: tuple, kwargs: dict, result: Any) -> None:
    """After a successful tool call: notifications about the resources it changed."""
    bound = inspect.signature(fn).bind_partial(*args, **kwargs)
    bound.apply_defaults()
    notify_soon(changed_uris(tool_name, dict(bound.arguments), result))


def _watched_mailboxes() -> set[str]:
    from .imap_idle import mailbox_key

    try:
        from . import config

        names = config.get_settings().watch_mailbox_list
    except Exception:  # noqa: BLE001 — only for a log line; the default is enough
        names = ["INBOX"]
    return {mailbox_key(name) for name in names}


def coverage_note(uri: str) -> str | None:
    """What a subscription to uri gives notifications about, when it is not new mail from outside.

    None for a watched mailbox (where new mail from the outside world also gives
    a notification). Only used for the log when a subscription is accepted.
    """
    from .imap_idle import mailbox_key
    from .resources import parse_mailbox_uri

    if uri.startswith("mailbox://"):
        try:
            name = mailbox_key(parse_mailbox_uri(uri))
        except ValueError:
            return None
        if name in _watched_mailboxes():
            return None
        return (
            f"{uri} ligger utanför PROTONMAIL_WATCH_MAILBOXES: notis bara när serverns egna "
            "verktyg ändrar mappen, inte för nya mejl eller ändringar från andra klienter"
        )
    return (
        f"{uri}: notis bara när serverns egna verktyg ändrar resursen, inte för ändringar "
        "från andra klienter"
    )


def register(server: Any) -> None:
    """Install the subscriptions on the server. Repeated calls do nothing.

    The handlers are put on the low-level server (the SDK's private
    _lowlevel_server); MCPServer has no public way to handle resources/subscribe.
    """
    lowlevel = server._lowlevel_server
    if getattr(lowlevel, "_protonmail_subscriptions", False):
        return

    async def _subscribe(ctx: Any, params: SubscribeRequestParams) -> EmptyResult:
        registry.subscribe(ctx.session, params.uri)
        # Always accepted (every valid resource can be changed by the server's tools,
        # and resources/subscribe has no response to put a warning in); the log says
        # when new mail and changes from outside give no notification.
        note = coverage_note(params.uri)
        if note:
            logger.info("Prenumeration: %s", note)
        return EmptyResult()

    async def _unsubscribe(ctx: Any, params: UnsubscribeRequestParams) -> EmptyResult:
        registry.unsubscribe(ctx.session, params.uri)
        return EmptyResult()

    lowlevel.add_request_handler("resources/subscribe", SubscribeRequestParams, _subscribe)
    lowlevel.add_request_handler("resources/unsubscribe", UnsubscribeRequestParams, _unsubscribe)
    lowlevel._protonmail_subscriptions = True
