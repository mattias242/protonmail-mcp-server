"""BDD steps for efterfix_skick_trasig_adress.feature (shared steps in conftest.py)."""
import logging

import pytest
from pytest_bdd import parsers, scenarios, then, when

from tests.llm_skick_support import call_tool, make_app, record_smtp

from .conftest import _run, _settings

scenarios("efterfix_skick_trasig_adress.feature")


@pytest.fixture(autouse=True)
def _all_logs(caplog):
    caplog.set_level(logging.DEBUG)


def _call(state, tool, args):
    settings = _settings(state)
    app = make_app(settings, state["spy"])
    with record_smtp(state["spy"]) as captured:
        state["captured"] = captured
        _run(state, lambda: call_tool(tool, args, app, settings))


@when(parsers.parse("""the LLM sends an email to "{to}" with a blind copy '{bcc}'"""))
def llm_sends(state, to, bcc):
    _call(state, "send_email", {"to": to, "bcc": bcc, "subject": "Hej", "body": "Hej"})


@when(parsers.parse("""the LLM creates a draft to "{to}" with a blind copy '{bcc}'"""))
def llm_drafts(state, to, bcc):
    _call(state, "create_draft", {"to": to, "bcc": bcc, "subject": "Hej", "body": "Hej"})


@then("the error should not be an unexpected error")
def not_unexpected(state):
    assert "Oväntat fel" not in str(state["error"])


@then(parsers.parse('the server\'s log should not contain "{text}"'))
def log_lacks(caplog, text):
    # pytest-bdd itself logs the step text at DEBUG; only the server's logs count
    server_log = "\n".join(
        f"{r.getMessage()}\n{r.exc_text or ''}" for r in caplog.records if not r.name.startswith("pytest_bdd")
    )
    assert server_log, "inget loggades alls — fångas loggarna?"
    assert text not in server_log
