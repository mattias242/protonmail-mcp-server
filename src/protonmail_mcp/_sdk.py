"""The only place that imports the server parts of the MCP SDK (mcp 2.x).

The rest of the package imports from here, so that a change of SDK version only
changes this file and the few places that use the SDK's internals
(server.py, resources.py, subscriptions.py).
"""
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.server.mcpserver.resources import DEFAULT_RESOURCE_SECURITY, Resource, ResourceTemplate
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.exceptions import MCPError
from mcp.shared.uri_template import UriTemplate
from mcp.types import INVALID_PARAMS, EmptyResult, SubscribeRequestParams, ToolAnnotations, UnsubscribeRequestParams

__all__ = [
    "DEFAULT_RESOURCE_SECURITY",
    "INVALID_PARAMS",
    "MCPError",
    "Context",
    "EmptyResult",
    "MCPServer",
    "Resource",
    "ResourceError",
    "ResourceTemplate",
    "SubscribeRequestParams",
    "ToolAnnotations",
    "ToolError",
    "TransportSecuritySettings",
    "UnsubscribeRequestParams",
    "UriTemplate",
]
