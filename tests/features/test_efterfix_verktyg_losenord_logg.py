"""BDD: the password does not leak in the lifespan's error log (efterfix-verktyg, S4)."""
import asyncio
import logging

from pydantic import ValidationError
from pytest_bdd import scenarios, given, when, then, parsers

import protonmail_mcp.config as config
from protonmail_mcp.server import lifespan, mcp

scenarios("efterfix_verktyg_losenord_logg.feature")


@given(parsers.parse(
    'PROTONMAIL_PASSWORD is "{password}" and PROTONMAIL_USERNAME is missing'
))
def password_without_username(monkeypatch, password):
    monkeypatch.delenv("PROTONMAIL_USERNAME", raising=False)
    monkeypatch.setenv("PROTONMAIL_PASSWORD", password)
    # No .env may fill in the username
    monkeypatch.setattr(config, "get_settings", lambda: config.Settings(_env_file=None))


@when("the server starts", target_fixture="outcome")
def start_server(caplog):
    async def run():
        async with lifespan(mcp):
            pass

    caplog.set_level(logging.ERROR)
    try:
        asyncio.run(run())
    except ValidationError as exc:
        return {"error": exc, "log": caplog.text}
    return {"error": None, "log": caplog.text}


@then(parsers.parse('the start should fail with a configuration error that mentions "{field}"'))
def failed(outcome, field):
    assert outcome["error"] is not None
    assert field in str(outcome["error"])


@then(parsers.parse('the log should not contain "{secret}"'))
def log_clean(outcome, secret):
    assert "Kunde inte läsa konfiguration" in outcome["log"]
    assert secret not in outcome["log"]


@then(parsers.parse('the error message should not contain "{secret}"'))
def error_clean(outcome, secret):
    assert secret not in str(outcome["error"])
