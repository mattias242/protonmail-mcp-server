"""Helpers for the llm-kontrakt tests: a real MCP client session (in memory).

The calls go client → the server → tool as for a real model, so that
schemas, annotations, instructions and error messages are tested as the model sees
them. The lifespan is replaced by fakes; nothing reaches Bridge.
"""
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

from protonmail_mcp.server import AppContext, mcp, register_tools
from tests import sdk_support as sdk


@asynccontextmanager
async def client_session(monkeypatch, imap=None, smtp=None):
    """A ClientSession against the server with imap/smtp fakes (AsyncMock by default).

    The tool calls read the configuration (policy, audit log, password
    masking in errors). The tests get test settings of their own instead of
    relying on an earlier test happening to have cached get_settings() or on
    a .env existing, so that every test file can run on its own.
    """
    register_tools()
    use_test_settings(monkeypatch)
    app = AppContext(imap=imap or AsyncMock(), smtp=smtp or AsyncMock())

    @asynccontextmanager
    async def lifespan(_server):
        yield app

    sdk.set_lifespan(monkeypatch, mcp, lifespan)
    async with sdk.connect(mcp) as session:
        yield session


def use_test_settings(monkeypatch):
    """Test settings for get_settings(), independent of .env and earlier tests."""
    from protonmail_mcp import config

    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    # No cached Settings from an earlier test (or a real .env) may leak in
    # (get_settings may already have been replaced by the test; then there is no cache)
    cache_clear = getattr(config.get_settings, "cache_clear", None)
    if cache_clear is not None:
        cache_clear()
    settings = config.Settings()
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    return settings


def text_of(result) -> str:
    return " ".join(getattr(c, "text", "") for c in result.content)
