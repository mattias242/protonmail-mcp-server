"""Helpers for the efterfix-resurser tests: client sessions that collect resource notifications.

Builds on tests/mcp_resurser_support.client_session (a real MCP client session in
memory, fakes instead of Bridge).
"""
from tests import sdk_support as sdk
from tests.mcp_resurser_support import client_session  # noqa: F401 — re-exported


class Collector:
    """A message handler that collects the URIs in notifications/resources/updated."""

    def __init__(self):
        self.uris: list[str] = []

    async def __call__(self, message):
        uri = sdk.resource_updated_uri(message)
        if uri is not None:
            self.uris.append(uri)
