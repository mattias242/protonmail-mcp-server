"""BDD: create_folder with a name in use gives an understandable Swedish error (L5)."""
import asyncio
from unittest.mock import MagicMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.folders import create_folder
from tests.fix_flytta_bridge import make_client

scenarios("efterfix_live_mappnamn.feature")


@pytest.fixture
def mapp(monkeypatch):
    imap, fake = make_client(monkeypatch)
    ctx = MagicMock()
    ctx.request_context.lifespan_context.imap = imap
    return {"ctx": ctx, "bridge": fake, "errors": []}


@given(parsers.parse('the label "{name}" exists'))
def label_exists(mapp, name):
    mapp["bridge"].add(name, "1")


@given("Bridge refuses CREATE with Proton's error for a name in use")
def refuse_create(mapp):
    mapp["bridge"].refuse["CREATE"] = (
        "failed to create label: A label or folder with this name already exists (Code=2500, Status=409)"
    )


@when(parsers.parse('I create "{name}"'))
def create(mapp, name):
    try:
        asyncio.run(create_folder(mapp["ctx"], name=name))
    except ValueError as exc:
        mapp["errors"].append(str(exc))


@then(parsers.parse('the error should explain in Swedish that the name is already used by "{other}"'))
def explained(mapp, other):
    assert mapp["errors"], "inget fel"
    text = mapp["errors"][0]
    assert other in text and "redan" in text and "unika" in text
