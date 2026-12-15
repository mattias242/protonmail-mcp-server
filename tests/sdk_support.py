"""The tests' only way to the MCP SDK's parts (in-memory session, internal lists).

The tests use the helpers here instead of the SDK's private attributes
(_tool_manager, _mcp_server …) and version-dependent types, so that a change of
SDK version (mcp 1.x → 2.x) only changes this file and protonmail_mcp._sdk.

Results from the client are preferably read via wire() (wire format, camelCase as on
the wire), so that the tests do not depend on the SDK's attribute names.
"""
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import anyio
from mcp import Client, types
from mcp.client._memory import InMemoryTransport
from mcp.server.lowlevel.server import NotificationOptions
from mcp.shared.exceptions import MCPError

from protonmail_mcp._sdk import Context, MCPServer, ToolError

__all__ = [
    "Context", "MCPError", "MCPServer", "ToolError",
    "call_tool", "capabilities", "connect", "error_message", "get_tool", "init_info",
    "init_options", "list_prompts", "list_resources", "list_templates", "list_tools",
    "lowlevel", "make_context", "patch_run", "resource_updated_uri", "set_lifespan", "wire",
]


def wire(model: Any) -> dict:
    """An SDK model as a dict in wire format (camelCase, without None fields)."""
    return model.model_dump(mode="json", by_alias=True, exclude_none=True)


def lowlevel(server: MCPServer) -> Any:
    """The low-level server under MCPServer (private in the SDK)."""
    return server._lowlevel_server


def set_lifespan(monkeypatch, server: MCPServer, lifespan) -> None:
    """Replace the server's lifespan (fakes instead of Bridge) during the test."""
    monkeypatch.setattr(lowlevel(server), "lifespan", lifespan)


class _GatedRead:
    """The client's read stream, which stops reading when stop_reading is set.

    Like a client that has stopped reading stdout: the server's writes get stuck when
    the memory stream's buffer is full.
    """

    def __init__(self, stream: Any, stop_reading: anyio.Event) -> None:
        self._stream = stream
        self._stop = stop_reading

    @property
    def last_context(self) -> Any:
        return getattr(self._stream, "last_context", None)

    async def __aenter__(self) -> "_GatedRead":
        await self._stream.__aenter__()
        return self

    async def __aexit__(self, *exc: Any) -> Any:
        return await self._stream.__aexit__(*exc)

    def __aiter__(self) -> "_GatedRead":
        return self

    async def __anext__(self) -> Any:
        if self._stop.is_set():
            await anyio.sleep_forever()
        return await self._stream.__anext__()


@asynccontextmanager
async def _gated_transport(server: MCPServer, stop_reading: anyio.Event):
    async with InMemoryTransport(server) as (read, write):
        yield _GatedRead(read, stop_reading), write


@asynccontextmanager
async def connect(server: MCPServer, message_handler=None, *, stop_reading: anyio.Event | None = None):
    """An initialised client against the server, in memory (JSON-RPC as for real).

    The protocol before 2026-07-28 (mode="legacy"), which today's clients speak and
    which the subscriptions (resources/subscribe) require. The client has the methods
    list_tools, call_tool, list_resources, list_resource_templates,
    read_resource, subscribe_resource, unsubscribe_resource, list_prompts,
    get_prompt and send_ping. Send URIs as str. No responses are cached.

    stop_reading: when it is set the client stops reading from the server (a client
    that hangs). The client's notification handler otherwise runs in parallel with the reading
    and cannot make the server wait.
    """
    target = server if stop_reading is None else _gated_transport(server, stop_reading)
    async with Client(target, mode="legacy", message_handler=message_handler, cache=None) as client:
        yield client


def init_info(session: Any) -> dict:
    """What the client got on connecting: serverInfo, instructions and capabilities."""
    return {
        "serverInfo": {"name": session.server_info.name, "version": session.server_info.version},
        "instructions": session.instructions,
        "capabilities": wire(session.server_capabilities),
    }


def error_message(exc: MCPError) -> str:
    """The error message in a JSON-RPC error the client got."""
    return exc.message


def resource_updated_uri(message: Any) -> str | None:
    """The URI in a notifications/resources/updated, otherwise None."""
    if isinstance(message, types.ResourceUpdatedNotification):
        return str(message.params.uri)
    return None


# --- The server's registered parts, without a client -------------------------


def list_tools(server: MCPServer) -> list[Any]:
    """Registrerade verktyg (SDK:ns Tool: name, parameters, fn, fn_metadata, run)."""
    return server._tool_manager.list_tools()


def get_tool(server: MCPServer, name: str) -> Any:
    return server._tool_manager.get_tool(name)


def list_resources(server: MCPServer) -> list[Any]:
    return server._resource_manager.list_resources()


def list_templates(server: MCPServer) -> list[Any]:
    return server._resource_manager.list_templates()


def list_prompts(server: MCPServer) -> list[Any]:
    return server._prompt_manager.list_prompts()


def capabilities(server: MCPServer, **notification_options: bool) -> dict:
    """The capabilities the server announces at initialize (protocol before 2026), in wire format.

    notification_options: e.g. resources_changed=True (NotificationOptions).
    """
    return wire(lowlevel(server).get_capabilities(NotificationOptions(**notification_options), {}))


def init_options(server: MCPServer) -> dict:
    """Name, version and instructions the server sends at initialize."""
    options = lowlevel(server).create_initialization_options()
    return {"name": options.server_name, "version": options.server_version, "instructions": options.instructions}


def make_context(server: MCPServer, app: Any) -> Context:
    """A Context with app as the lifespan context (as during a real call)."""
    return Context(request_context=SimpleNamespace(lifespan_context=app), mcp_server=server)


async def call_tool(server: MCPServer, name: str, arguments: dict[str, Any], app: Any) -> Any:
    """Call a tool through the server's call_tool (policy guard, schema, error wrapping).

    Errors are raised as ToolError with the original exception as __cause__.
    """
    return await server.call_tool(name, arguments, make_context(server, app))


def patch_run(monkeypatch) -> dict:
    """Replace MCPServer.run with one that only captures the server: {"server": …} after the start."""
    captured: dict = {}
    monkeypatch.setattr(MCPServer, "run", lambda self, *a, **k: captured.setdefault("server", self))
    return captured
