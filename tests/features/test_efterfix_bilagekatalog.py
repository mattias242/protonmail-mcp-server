"""BDD steps for efterfix_bilagekatalog.feature (review 2, S1).

Everything is built under tmp_path: a fake home directory with ~/.ssh and ~/Downloads.
"""
import asyncio
import logging
import os
from pathlib import Path

import pytest
from pydantic import ValidationError
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import attachments as att
from protonmail_mcp.config import Settings, get_settings
from protonmail_mcp.server import lifespan, mcp

scenarios("efterfix_bilagekatalog.feature")

PRIVATE_KEY = (
    "-----BEGIN OPENSSH PRIVATE KEY-----\n"
    "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW\n"
    "-----END OPENSSH PRIVATE KEY-----\n"
)


@pytest.fixture
def state():
    return {}


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir(mode=0o700)
    monkeypatch.setenv("PROTONMAIL_USERNAME", "me@proton.me")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pw")
    monkeypatch.setenv("PROTONMAIL_ATTACHMENT_DIR", str(home / "Downloads" / "protonmail-mcp"))
    get_settings.cache_clear()
    yield home
    get_settings.cache_clear()


@pytest.fixture
def root(home):
    return home / "Downloads" / "protonmail-mcp"


def _files(directory: Path) -> set[Path]:
    return {p for p in directory.rglob("*") if p.is_file() and not p.is_symlink()}


@given(parsers.parse(
    'a home directory with a private key in "{key}" and a secret in "{secret}"'
))
def home_with_secrets(home, state, key, secret):
    (home / key).parent.mkdir(mode=0o700, parents=True)
    (home / key).write_text(PRIVATE_KEY)
    (home / secret).parent.mkdir(parents=True, exist_ok=True)
    (home / secret).write_text("PROTONMAIL_PASSWORD=hemligt\n")
    (home / "projekt" / "anteckning.txt").write_text("privat anteckning\n")


@given(parsers.parse('the attachment directory is the symlink "{link}" pointing to "{target}"'))
def root_is_symlink(home, state, link, target):
    (home / link).parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, home / link)
    state["files_before"] = _files(home)


@given(parsers.parse('"{name}" is a symlink to the home directory'))
def ancestor_is_symlink(home, name):
    os.symlink(".", home / name)


@given(parsers.parse('the attachment directory is "{rel}" with the file "{name}"'))
def root_with_file(home, root, rel, name):
    assert home / rel == root
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(b"%PDF-1.4 data")


@given("the attachment directory has mode 777")
def root_world_writable(root):
    root.chmod(0o777)


@given("the attachment directory is owned by another user")
def root_foreign_owner(monkeypatch):
    other = os.getuid() + 1
    monkeypatch.setattr(att, "_current_uid", lambda: other, raising=False)


@given(parsers.parse(
    'a hard link "{name}" in the attachment directory to "{target}" in the home directory'
))
def hard_link(home, root, name, target):
    os.link(home / target, root / name)


@given(parsers.parse('"{name}" in the attachment directory contains a private OpenSSH key'))
def file_with_key(root, name):
    (root / name).write_text("Faktura 2026\n" + PRIVATE_KEY)


@given(parsers.parse('PROTONMAIL_ATTACHMENT_DIR is "{value}"'))
def env_relative(home, monkeypatch, value):
    monkeypatch.setenv("PROTONMAIL_ATTACHMENT_DIR", value)


@given(parsers.parse('PROTONMAIL_ATTACHMENT_DIR points to "{rel}", which does not exist'))
def env_missing(home, root, rel):
    assert home / rel == root
    assert not root.exists()


def _send(state, name):
    try:
        state["parts"] = att.load_for_sending([name])
    except ValueError as exc:
        state["error"] = exc


@when(parsers.parse('I try to send the file "{name}" as an attachment'))
def send_file(state, name):
    _send(state, name)


@when(parsers.parse('I try to send the absolute path to "{rel}" as an attachment'))
def send_absolute(home, state, rel):
    _send(state, str(home / rel))


@when(parsers.parse('an attachment is saved with the file name "{name}"'))
def save_file(state, name):
    try:
        state["saved"] = att.get_store().save(name, b"ssh-ed25519 AAAA angripare")
    except ValueError as exc:
        state["error"] = exc


@when("the settings are read in")
def read_settings(state):
    try:
        state["settings"] = Settings(_env_file=None)
    except ValidationError as exc:
        state["error"] = exc


@when("the server starts")
def start_server(state, caplog):
    async def run():
        async with lifespan(mcp):
            state["started"] = True

    caplog.set_level(logging.WARNING, logger="protonmail_mcp")
    asyncio.run(run())
    state["log"] = caplog.text


@then(parsers.parse('the send should be rejected with an error that mentions "{text}"'))
def send_rejected(state, text):
    assert "parts" not in state, "bilagan byggdes"
    assert text in str(state["error"])


@then(parsers.parse('the save should be rejected with an error that mentions "{text}"'))
def save_rejected(state, text):
    assert "saved" not in state, f"sparades som {state.get('saved')}"
    assert text in str(state["error"])


@then("no new file should exist in the home directory")
def nothing_new(home, state):
    assert _files(home) == state["files_before"]


@then(parsers.parse('loading should fail with an error that mentions "{text}"'))
def settings_rejected(state, text):
    assert "settings" not in state
    assert text in str(state["error"])


@then("the attachment directory should exist with mode 700")
def root_created(root):
    assert root.is_dir() and not root.is_symlink()
    assert (root.stat().st_mode & 0o777) == 0o700


@then("the server should have started")
def server_started(state):
    assert state.get("started") is True


@then("the log should warn about the attachment directory")
def log_warns(state):
    assert "Bilagekatalogen" in state["log"]
    assert "symlänk" in state["log"]


@then(parsers.parse('the symlink "{link}" should remain'))
def symlink_kept(home, link):
    assert (home / link).is_symlink()


@then(parsers.parse('an attachment with the name "{name}" should have been built'))
def part_built(state, name):
    assert "error" not in state, state.get("error")
    [part] = state["parts"]
    assert part.get_filename() == name
