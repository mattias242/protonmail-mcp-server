import functools
import inspect
import logging
from collections.abc import Callable
from typing import Any, TypeVar

from .._sdk import Context
from .._sdk import ToolAnnotations

from ..server import AppContext, mcp
from ._errors import with_error_messages

F = TypeVar("F", bound=Callable[..., Any])

logger = logging.getLogger(__name__)


def _get_app(ctx: Context) -> AppContext:
    """Get the AppContext from the MCP Context."""
    return ctx.request_context.lifespan_context


def tool(
    title: str,
    *,
    read_only: bool,
    destructive: bool,
    idempotent: bool,
    open_world: bool,
) -> Callable[[F], F]:
    """Register a tool on the server with a title and annotations.

    Every tool is registered through here. The classification must be given
    explicitly (no defaults), so that a new tool is not mislabelled by
    mistake — MCP's own defaults are destructiveHint=True and
    openWorldHint=True. tests/unit/test_llm_kontrakt_annoteringar.py has
    the table of how every tool is classified.

    - read_only: changes nothing (neither mailbox nor files)
    - destructive: can delete, move, replace or remove something, or does
      something that cannot be undone (sending)
    - idempotent: the same call again changes nothing more
    - open_world: reaches the outside world (sends email to others)

    The server gets the function wrapped in with_error_messages (tools/_errors.py):
    exceptions become understandable errors instead of internal texts and
    stack traces. Tools that are not read_only are also wrapped in notify_after,
    which after a successful call notifies the subscribers of the resources
    that changed (subscriptions.TOOL_CHANGES). The function itself is returned
    unchanged, so that it can be called directly in tests.
    """
    annotations = ToolAnnotations(
        title=title,
        readOnlyHint=read_only,
        destructiveHint=destructive,
        idempotentHint=idempotent,
        openWorldHint=open_world,
    )

    def register(fn: F) -> F:
        wrapped = with_error_messages(fn, fn.__name__, open_world=open_world)
        if not read_only:
            wrapped = notify_after(wrapped, fn.__name__)
        # The same description on every Python version: 3.13+ removes the docstring's
        # indentation at compile time, 3.12 does not
        description = inspect.cleandoc(fn.__doc__ or "")
        mcp.tool(name=fn.__name__, title=title, description=description, annotations=annotations)(wrapped)
        return fn

    return register


def notify_after(fn: Callable[..., Any], tool_name: str) -> Callable[..., Any]:
    """After-call hook: notifications to subscribers when the tool succeeded.

    The notifications are sent in the background (subscriptions.notify_soon), so
    that the tool response never waits for a slow session. An error in the hook
    is logged and never affects the tool's response; an error in the tool is
    passed through untouched and gives no notification. Signature and docstring
    are kept (functools.wraps), so that the SDK builds the same schema.
    """

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        result = await fn(*args, **kwargs)
        try:
            from .. import subscriptions

            subscriptions.notify_after_tool(tool_name, fn, args, kwargs, result)
        except Exception as exc:  # noqa: BLE001 — the notification must never fail the tool
            logger.warning("Notiser efter %s kunde inte schemaläggas: %s", tool_name, exc)
        return result

    wrapper._notifies_subscribers = True  # type: ignore[attr-defined]
    return wrapper


# Vanliga klassningar
READ_ONLY = dict(read_only=True, destructive=False, idempotent=True, open_world=False)
SETS_STATE = dict(read_only=False, destructive=False, idempotent=True, open_world=False)
ADDS = dict(read_only=False, destructive=False, idempotent=False, open_world=False)
DESTRUCTIVE = dict(read_only=False, destructive=True, idempotent=False, open_world=False)
SENDS = dict(read_only=False, destructive=True, idempotent=False, open_world=True)
