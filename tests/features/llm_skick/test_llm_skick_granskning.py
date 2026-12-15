"""BDD-steg för llm_skick_granskning.feature (gemensamma steg i conftest.py)."""
import json
import logging
import os
import stat

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import imap_bulk
from protonmail_mcp.smtp_client import SMTPClient
from tests.llm_skick_support import call_tool, record_smtp, working_imap

from .conftest import _run, _settings

scenarios("llm_skick_granskning.feature")


@pytest.fixture(autouse=True)
def audit_records(caplog):
    caplog.set_level(logging.INFO, logger="protonmail_mcp.audit")
    return caplog


def _entries(caplog) -> list[dict]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == "protonmail_mcp.audit" and r.levelno == logging.INFO]


@given("the audit log is to be written to a file that does not exist yet")
def audit_file(state, tmp_path):
    state["audit_path"] = tmp_path / "granskning.jsonl"
    state["overrides"]["audit_log"] = str(state["audit_path"])


@given("the audit log is to be written to a symlink that points to another file")
def audit_symlink(state, tmp_path):
    target = tmp_path / "annan.txt"
    target.write_text("orörd\n")
    link = tmp_path / "granskning.jsonl"
    link.symlink_to(target)
    state["symlink_target"] = target
    state["overrides"]["audit_log"] = str(link)


@given(parsers.parse('Bridge has the emails with UID "{uids}" in every mailbox'))
def bridge_has(state, uids):
    state["existing"] = set(uids.split(","))


@when(parsers.parse('the code sends an email to "{to}" with the subject "{subject}" and the text "{body}"'))
def send(state, to, subject, body):
    smtp = SMTPClient(_settings(state))
    with record_smtp(state["spy"]) as captured:
        state["captured"] = captured
        _run(state, lambda: smtp.send_email(to=to, subject=subject, body=body))


@when(parsers.parse('the LLM moves UID "{uid}" in "{mailbox}" to "{target}"'))
def llm_moves(state, uid, mailbox, target):
    from types import SimpleNamespace

    settings = _settings(state)
    app = SimpleNamespace(imap=working_imap(settings, state["existing"]), smtp=SMTPClient(settings))
    _run(state, lambda: call_tool("move_email", {"uid": uid, "mailbox": mailbox, "target_mailbox": target}, app, settings))


@when(parsers.parse('the code moves the UIDs "{uids}" in "{mailbox}" to "{target}" with a bulk move'))
def bulk_move(state, uids, mailbox, target):
    imap = working_imap(_settings(state), state["existing"])
    _run(state, lambda: imap_bulk.move(imap, mailbox, uids.split(","), target))


def _entry(caplog, action):
    found = [e for e in _entries(caplog) if e["action"] == action]
    assert found, f"ingen rad med action={action}: {_entries(caplog)}"
    return found[-1]


@then(parsers.parse('the audit log should have a line with the action "{action}" and the result "{result}"'))
def has_entry(state, audit_records, action, result):
    entry = _entry(audit_records, action)
    assert entry["result"] == result
    assert "ts" in entry
    state["entry"] = entry


@then(parsers.parse('the line should have the recipient count {count:d} but not the address "{address}", and the email\'s Message-ID'))
def entry_recipients_and_id(state, count, address):
    assert state["entry"]["recipients"] == {"count": count}
    assert address not in json.dumps(state["entry"], ensure_ascii=False)
    assert state["entry"]["message_id"] == state["captured"].message["Message-ID"]


@then(parsers.parse('the line should have the recipient count {count:d} but not the address "{address}"'))
def entry_recipients(state, count, address):
    assert state["entry"]["recipients"] == {"count": count}
    assert address not in json.dumps(state["entry"], ensure_ascii=False)


@then(parsers.parse('the file\'s line should have the recipients "{addresses}"'))
def file_entry_recipients(state, addresses):
    lines = state["audit_path"].read_text().strip().splitlines()
    entries = [json.loads(line) for line in lines if json.loads(line)["action"] == "send"]
    assert entries[-1]["recipients"] == addresses.split(", ")


@then(parsers.parse('the line should not contain "{subject}", "{body}" or the password'))
def entry_has_no_content(state, audit_records, subject, body):
    text = "\n".join(r.getMessage() for r in audit_records.records)
    for secret in (subject, body, "pw"):
        assert secret not in json.dumps(state["entry"], ensure_ascii=False)
    assert subject not in text and body not in text


@then(parsers.parse('the line should have the tool "{tool}", the mailbox "{mailbox}" and the UIDs "{uids}"'))
def entry_tool_mailbox_uids(state, tool, mailbox, uids):
    entry = state["entry"]
    assert entry["tool"] == tool
    assert entry["mailbox"] == mailbox
    assert entry["uids"] == uids.split(",")


@then(parsers.parse('the line should say that UID "{ok}" succeeded and UID "{failed}" failed'))
def entry_bulk(state, ok, failed):
    assert state["entry"]["ok_uids"] == [ok]
    assert state["entry"]["failed_uids"] == [failed]


@then(parsers.parse('the line should have the tool "{tool}"'))
def entry_tool(state, tool):
    assert state["entry"]["tool"] == tool


@then("the file should have mode 0600")
def file_mode(state):
    assert stat.S_IMODE(os.stat(state["audit_path"]).st_mode) == 0o600


@then(parsers.parse('the file should contain a JSON line with the action "{action}"'))
def file_has_line(state, action):
    lines = state["audit_path"].read_text().splitlines()
    assert [json.loads(line)["action"] for line in lines] == [action]


@then("the file the symlink points to should be untouched")
def symlink_target_untouched(state):
    assert state["symlink_target"].read_text() == "orörd\n"


@then("a warning about the audit log should have been logged")
def warning_logged(audit_records):
    assert any(r.levelno == logging.WARNING and "granskningslogg" in r.getMessage() for r in audit_records.records)
