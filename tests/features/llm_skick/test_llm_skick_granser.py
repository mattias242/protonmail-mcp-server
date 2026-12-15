"""BDD steps for llm_skick_granser.feature (shared steps in conftest.py).

The same SMTPClient is used throughout the scenario (the counter lives in memory),
with a clock that the scenario controls.
"""
import pytest
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp.smtp_client import SMTPClient
from tests.llm_skick_support import record_smtp

from .conftest import _run, _settings

scenarios("llm_skick_granser.feature")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


def _client(state, clock):
    if "smtp" not in state:
        state["smtp"] = SMTPClient(_settings(state))
        state["smtp"]._clock = clock
        state["sent"] = []
    return state["smtp"]


def _send(state, clock, to):
    smtp = _client(state, clock)
    state["error"] = None
    with record_smtp(state["spy"]) as captured:
        state["captured"] = captured
        _run(state, lambda: smtp.send_email(to=to, subject="Hej", body="Hej"))
    state["sent"] += captured.sent


@when(parsers.parse("the code sends an email to {count:d} different recipients"))
def send_to_many(state, clock, count):
    _send(state, clock, [f"m{i}@exempel.se" for i in range(count)])


@when(parsers.parse("the code sends {count:d} emails in a row"))
def send_many(state, clock, count):
    for _ in range(count):
        _send(state, clock, "anna@exempel.se")
        assert state["error"] is None, repr(state["error"])


@when(parsers.parse('the code sends an email to "{to}"'))
def send_one(state, clock, to):
    _send(state, clock, to)


@when(parsers.parse("{minutes:d} minutes pass"))
def time_passes(clock, minutes):
    clock.now += minutes * 60


@then(parsers.parse("only {count:d} emails should have been sent"))
def sent_count(state, count):
    assert len(state["sent"]) == count
