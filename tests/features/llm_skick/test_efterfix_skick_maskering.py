"""BDD-steg för efterfix_skick_maskering.feature (gemensamma steg i conftest.py)."""
import json
import logging

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.smtp_client import SMTPClient
from tests.llm_skick_support import record_smtp

from .conftest import _run, _settings

scenarios("efterfix_skick_maskering.feature")


@pytest.fixture(autouse=True)
def _audit_logs(caplog):
    caplog.set_level(logging.INFO, logger="protonmail_mcp.audit")


@given(parsers.parse("Bridge refuses the recipient '{address}'"))
def bridge_refuses(state, address):
    state["refuse"] = address


@when(parsers.parse(
    """the code directly in the SMTP client sends an email to "{to}" with the blind copy '{bcc}'"""
))
def send_with_secret_bcc(state, to, bcc):
    smtp = SMTPClient(_settings(state))
    with record_smtp(state["spy"]) as captured:
        if "refuse" in state:
            captured.refused[state["refuse"]] = (550, "no such user")
        state["captured"] = captured
        _run(state, lambda: smtp.send_email(to=to, bcc=bcc, subject="Hej", body="Hej"))


def _audit_line(caplog):
    lines = [r.getMessage() for r in caplog.records if r.name == "protonmail_mcp.audit"]
    assert lines, "ingen granskningsrad loggades"
    return lines[-1]


@then(parsers.parse('the audit line on stderr should not contain "{text}"'))
def stderr_lacks(caplog, text):
    assert text not in _audit_line(caplog)


@then(parsers.parse("the audit line on stderr should mention that {count:d} of the recipients were refused"))
def stderr_mentions_refused(caplog, count):
    entry = json.loads(_audit_line(caplog))
    assert entry["result"] == "error"
    assert f"vägrade {count}" in entry["error"]
