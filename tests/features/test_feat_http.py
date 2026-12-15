"""BDD: the server over HTTP (Streamable HTTP) with an API key, for Perplexity behind Cloudflare Access."""
import asyncio
import logging

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import server
from tests import http_support as http
from tests import sdk_support as sdk

scenarios("feat_http.feature")


@pytest.fixture
def state():
    return {"allowed_hosts": ""}


@given("the server runs in HTTP mode with an API key")
def http_mode(monkeypatch, state):
    http.set_env(monkeypatch)


@given(parsers.parse('the server runs in HTTP mode with an API key and the host name "{host}"'))
def http_mode_with_host(monkeypatch, state, host):
    http.set_env(monkeypatch, allowed_hosts=host)
    state["allowed_hosts"] = host


@given("no API key is set")
def no_token(monkeypatch):
    http.set_env(monkeypatch, token=None)


@given(parsers.parse('the API key is "{token}"'))
def short_token(monkeypatch, token):
    http.set_env(monkeypatch, token=token)


async def _initialize(monkeypatch, state, *, headers=None, host=http.LOCAL_HOST):
    async with http.running_app(monkeypatch, allowed_hosts=state["allowed_hosts"]) as app:
        return await http.post_initialize(app, host=host, headers=headers)


@when("a client calls /mcp without a key")
def call_without_key(monkeypatch, state):
    state["response"] = asyncio.run(_initialize(monkeypatch, state))


@when("a client calls /mcp with the wrong key")
def call_with_wrong_key(monkeypatch, state):
    headers = {"Authorization": "Bearer " + "x" * len(http.TOKEN)}
    state["response"] = asyncio.run(_initialize(monkeypatch, state, headers=headers))


@when(parsers.parse('a client calls /mcp via "{host}" with the right key'))
def call_via_host(monkeypatch, state, host):
    headers = {"Authorization": f"Bearer {http.TOKEN}"}
    state["response"] = asyncio.run(_initialize(monkeypatch, state, headers=headers, host=host))


def _key_headers(header: str) -> dict:
    if header == "Authorization: Bearer":
        return {"Authorization": f"Bearer {http.TOKEN}"}
    return {header: http.TOKEN}


async def _tools(monkeypatch, state, headers, host=http.LOCAL_HOST):
    async with http.running_app(monkeypatch, allowed_hosts=state["allowed_hosts"]) as app:
        return await http.list_tools_over_http(app, headers=headers, host=host)


@when(parsers.parse('an MCP client connects over HTTP with the key as "{header}"'))
@when(parsers.parse('an MCP client connects over HTTP with the key in "{header}"'))
def connect_with_key(monkeypatch, state, header):
    state["tools"] = asyncio.run(_tools(monkeypatch, state, _key_headers(header)))


@when(parsers.parse('an MCP client connects over HTTP via "{host}" with the key as "{header}"'))
def connect_via_host(monkeypatch, state, host, header):
    state["tools"] = asyncio.run(_tools(monkeypatch, state, _key_headers(header), host=host))


@then("the response should be 401")
def is_401(state):
    assert state["response"].status_code == 401


@then("the response should not contain anything from the MCP server")
def no_mcp_content(state):
    body = state["response"].text
    assert "jsonrpc" not in body and "protonmail" not in body


@then("the response should not be 200")
def not_200(state):
    assert state["response"].status_code != 200


@then(parsers.parse("the client should see {count:d} tools"))
def sees_tools(state, count):
    assert len(state["tools"]) == count


@when(parsers.parse('the server is started with "{flag}"'))
def start_with_flag(monkeypatch, state, caplog):
    state["serve"] = http.capture_serve(monkeypatch)
    caplog.set_level(logging.ERROR)
    try:
        server.main(["--http"])
    except SystemExit as exc:
        state["exit"] = exc
    state["log"] = caplog.text


@when("the server is started without flags")
def start_without_flags(monkeypatch, state):
    http.set_env(monkeypatch)
    state["serve"] = http.capture_serve(monkeypatch)
    state["run"] = sdk.patch_run(monkeypatch)
    server.main([])


@then(parsers.parse('it should end with an error that mentions "{text}"'))
def exits_with_error(state, text):
    assert "exit" in state, "servern startade trots felet"
    assert state["exit"].code not in (0, None)
    assert text in state["log"]
    assert http.TOKEN not in state["log"]


@then("no HTTP server should have been started")
def no_http_server(state):
    assert state["serve"] == {}


@then("it should listen on 127.0.0.1")
def listens_on_localhost(state):
    assert "exit" not in state
    assert state["serve"]["host"] == "127.0.0.1"


@then("it should run over stdio")
def runs_stdio(state):
    assert state["serve"] == {}
    assert state["run"]["server"] is server.mcp
