"""BDD: resources, prompts and subscriptions however the server is started (mcp-resurser)."""
import runpy
import warnings

import pytest
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp import server
from tests import sdk_support as sdk

scenarios("mcp_resurser_startsatt.feature")


@pytest.fixture
def started(monkeypatch):
    """Captures the server that run() is called on, instead of starting stdio."""
    return sdk.patch_run(monkeypatch)


@when(parsers.parse("the server is started with {how}"))
def start(started, how):
    if how == '"python -m protonmail_mcp.server"':
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            runpy.run_module("protonmail_mcp.server", run_name="__main__")
    else:
        assert how == "kommandot protonmail-mcp"
        server.main()


@then(parsers.parse('the started server should have the resource "{uri}"'))
def has_resource(started, uri):
    assert uri in [str(r.uri) for r in sdk.list_resources(started["server"])]


@then(parsers.parse('the started server should have the resource templates "{first}" and "{second}"'))
def has_templates(started, first, second):
    templates = [t.uri_template for t in sdk.list_templates(started["server"])]
    assert first in templates and second in templates


@then(parsers.parse('the started server should have the prompts "{names}"'))
def has_prompts(started, names):
    listed = {p.name for p in sdk.list_prompts(started["server"])}
    assert {n.strip() for n in names.split(",")} <= listed


@then("the started server should advertise subscriptions to resources")
def announces_subscribe(started):
    assert sdk.capabilities(started["server"])["resources"]["subscribe"] is True
