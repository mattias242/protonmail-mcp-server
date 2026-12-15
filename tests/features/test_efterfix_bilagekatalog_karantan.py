"""BDD-steg för efterfix_bilagekatalog_karantan.feature (granskning 2, S5).

Själva xattr-anropet ersätts med en attrapp; det riktiga anropet provas i
tests/unit/test_efterfix_bilagekatalog_karantan.py (bara på macOS).
"""
import logging
import time

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import attachments as att

scenarios("efterfix_bilagekatalog_karantan.feature")


@pytest.fixture
def state():
    return {"calls": []}


@pytest.fixture(autouse=True)
def fake_xattr(state, monkeypatch):
    def fsetxattr(fd, name, value):
        state["calls"].append((fd, name, value))
        if state.get("fail"):
            raise OSError(45, "Operation not supported")

    monkeypatch.setattr(att, "_fsetxattr", fsetxattr, raising=False)


@given("the server runs on macOS")
def on_macos(monkeypatch):
    monkeypatch.setattr(att, "_is_macos", lambda: True, raising=False)


@given("the server runs on Linux")
def on_linux(monkeypatch):
    monkeypatch.setattr(att, "_is_macos", lambda: False, raising=False)


@given("the quarantine mark cannot be set")
def xattr_fails(state):
    state["fail"] = True


@given("an empty attachment directory for quarantine", target_fixture="root")
def empty_root(tmp_path):
    root = tmp_path / "bilagor"
    root.mkdir(mode=0o700)
    return root


@when(parsers.parse('the attachment "{name}" is saved'))
def save(root, state, name, caplog):
    caplog.set_level(logging.WARNING, logger="protonmail_mcp")
    state["before"] = int(time.time())
    state["path"] = att.AttachmentStore(root).save(name, b"<plist>CommandString</plist>")
    state["after"] = int(time.time())
    state["log"] = caplog.text


@then(parsers.parse('the saved file should have a quarantine mark from "{agent}"'))
def has_quarantine(state, agent):
    [(fd, name, value)] = state["calls"]
    assert isinstance(fd, int)
    assert name == b"com.apple.quarantine"
    assert value.decode("ascii").split(";")[2] == agent


@then(parsers.parse('the mark should have the flags "{flags}" and the current time'))
def flags_and_time(state, flags):
    [(_, _, value)] = state["calls"]
    got_flags, hex_time, _, rest = value.decode("ascii").split(";")
    assert got_flags == flags
    assert rest == ""
    assert state["before"] <= int(hex_time, 16) <= state["after"]


@then("the attachment should have been saved")
def saved(state):
    assert state["path"].read_bytes() == b"<plist>CommandString</plist>"


@then("no quarantine mark should have been attempted")
def not_attempted(state):
    assert state["calls"] == []


@then("the log should warn that the quarantine mark failed")
def warned(state):
    assert "karantän" in state["log"]
