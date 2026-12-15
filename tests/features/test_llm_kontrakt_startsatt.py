"""BDD: the tools are registered both via the entry point and with python -m (llm-kontrakt)."""
import runpy
import warnings

import pytest
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp import server
from tests import sdk_support as sdk

scenarios("llm_kontrakt_startsatt.feature")


@pytest.fixture
def started(monkeypatch):
    """Captures the server that run() is called on, instead of starting stdio."""
    return sdk.patch_run(monkeypatch)


def _names(mcp_server: sdk.MCPServer) -> set[str]:
    return {t.name for t in sdk.list_tools(mcp_server)}


@when(parsers.parse('the server is started with "python -m protonmail_mcp.server"'))
def start_as_module(started):
    with warnings.catch_warnings():
        # runpy warns that the module is already imported — that is intended here
        warnings.simplefilter("ignore", RuntimeWarning)
        runpy.run_module("protonmail_mcp.server", run_name="__main__")


@when("the server is started with the command protonmail-mcp")
def start_as_entrypoint(started):
    server.main()


@then("the started server should have the same tools as the command protonmail-mcp")
def same_tools_as_entrypoint(started):
    server.register_tools()
    assert _names(started["server"]) == _names(server.mcp)


@then(parsers.parse("the started server should have {count:d} tools"))
def has_tools(started, count):
    assert len(_names(started["server"])) == count
