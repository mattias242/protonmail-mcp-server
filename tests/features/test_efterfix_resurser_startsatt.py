"""BDD: python -m protonmail_mcp startar samma server (efterfix-resurser)."""
import runpy
import warnings

import pytest
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp import server
from tests import sdk_support as sdk

scenarios("efterfix_resurser_startsatt.feature")


@pytest.fixture
def started(monkeypatch):
    """Captures the server that run() is called on, instead of starting stdio."""
    return sdk.patch_run(monkeypatch)


@when('the server is started with "python -m protonmail_mcp"')
def start_package(started):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        runpy.run_module("protonmail_mcp", run_name="__main__", alter_sys=True)
    assert "server" in started, "python -m protonmail_mcp startade ingen server"


def _tool_names(srv):
    return {t.name for t in sdk.list_tools(srv)}


@then("the started server should have the same tools as with the command protonmail-mcp")
def same_tools(started):
    server.register_tools()
    assert started["server"] is server.mcp
    assert _tool_names(started["server"]) == _tool_names(server.mcp)
    assert len(_tool_names(started["server"])) > 0


@then('the started server should have the resource "mailboxes://" and subscriptions to resources')
def resources_and_subscribe(started):
    srv = started["server"]
    assert "mailboxes://" in [str(r.uri) for r in sdk.list_resources(srv)]
    assert sdk.capabilities(srv)["resources"]["subscribe"] is True


@then(parsers.parse('the started server should have the prompts "{names}"'))
def has_prompts(started, names):
    listed = {p.name for p in sdk.list_prompts(started["server"])}
    assert {n.strip() for n in names.split(",")} <= listed
