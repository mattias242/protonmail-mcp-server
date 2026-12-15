"""BDD steps for feat_bilagor_katalog.feature (the attachment directory's path safety)."""
import os
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.attachments import AttachmentStore
from protonmail_mcp.config import Settings, get_settings
from tests.feat_bilagor_support import attachment_env, unescape  # noqa: F401

scenarios("feat_bilagor_katalog.feature")


@pytest.fixture
def state():
    return {}


@pytest.fixture
def root(attachment_env):
    return attachment_env[0]


@pytest.fixture
def outside(attachment_env):
    return attachment_env[1]


def _store(root: Path) -> AttachmentStore:
    return AttachmentStore(root)


@given("an attachment directory that does not exist yet")
def missing_root(root):
    assert not root.exists()


@given("an empty attachment directory")
def empty_root(root):
    root.mkdir(mode=0o700)


@given(parsers.parse('an attachment directory that already contains "{name}" with the content "{content}"'))
def root_with_file(root, name, content):
    root.mkdir(mode=0o700)
    (root / name).write_text(content)


@given(parsers.parse('the file "{name}" in the attachment directory'))
def file_in_root(root, name):
    (root / name).write_bytes(b"%PDF-1.4 offert")


@given(parsers.parse('the subdirectory "{name}" in the attachment directory'))
def dir_in_root(root, name):
    (root / name).mkdir()


@given(parsers.parse('a file "{name}" outside the attachment directory'))
def file_outside(outside, state, name):
    target = outside / name
    target.write_text("hemligt")
    state["outside_file"] = target


@given(parsers.parse('a symlink "{name}" in the attachment directory that points to a file outside'))
def symlink_out(root, outside, state, name):
    target = outside / "mal.txt"
    target.write_text("orörd")
    state["outside_file"] = target
    (root / name).symlink_to(target)


@when(parsers.parse('an attachment is saved with the file name "{name}"'))
def save_attachment(root, state, name):
    state["saved"] = _store(root).save(unescape(name), b"innehall")


@when(parsers.parse('an attachment of the type "{ctype}" is saved with the file name "{name}"'))
def save_attachment_typed(root, state, ctype, name):
    state["saved"] = _store(root).save(unescape(name), b"innehall", content_type=ctype)


def _select(root, state, name):
    try:
        state["selected"] = _store(root).resolve_existing(name)
    except ValueError as exc:
        state["error"] = exc


@when(parsers.parse('I choose the file "{name}" to send'))
def select_file(root, state, name):
    _select(root, state, unescape(name))


@when(parsers.parse('I choose the absolute path to "{name}" to send'))
def select_absolute(root, state, name):
    _select(root, state, str(root / name))


@when("I choose the absolute path to the file outside to send")
def select_absolute_outside(root, state):
    _select(root, state, str(state["outside_file"]))


@then("the attachment directory should exist with mode 700")
def root_mode(root):
    assert root.is_dir()
    assert (root.stat().st_mode & 0o777) == 0o700


@then(parsers.parse('the file "{name}" should exist in the attachment directory'))
def file_exists(root, state, name):
    assert (root / name).is_file()
    assert not (root / name).is_symlink()
    assert state["saved"] == (root / name).resolve()


@then("nothing should have been written outside the attachment directory")
def nothing_outside(root):
    parent = root.parent
    written = {p for p in parent.rglob("*") if p.is_file()}
    assert written == {p for p in root.rglob("*") if p.is_file()}


@then(parsers.parse('"{name}" should still have the content "{content}"'))
def unchanged(root, name, content):
    assert (root / name).read_text() == content


@then("the file outside should be untouched")
def outside_untouched(state):
    assert state["outside_file"].read_text() == "orörd"


@then(parsers.parse('the chosen file should be "{name}" in the attachment directory'))
def selected_is(root, state, name):
    assert "error" not in state, state.get("error")
    assert state["selected"] == (root / name).resolve()


@then(parsers.parse('the choice should be rejected with an error that mentions "{text}"'))
def rejected(state, text):
    assert "selected" not in state
    assert text in str(state["error"])


@given("PROTONMAIL_ATTACHMENT_DIR points to a directory of its own")
def env_dir(attachment_env):
    pass


@given("PROTONMAIL_ATTACHMENT_DIR is not set")
def env_unset(attachment_env, monkeypatch):
    monkeypatch.delenv("PROTONMAIL_ATTACHMENT_DIR")


@when("the settings are read", target_fixture="settings")
def read_settings():
    get_settings.cache_clear()
    return Settings(_env_file=None)


@then("the attachment directory should be that directory")
def settings_dir(settings, root):
    assert settings.attachment_dir == root


@then(parsers.parse('the attachment directory should be "{path}" in the home directory'))
def settings_default(settings, path):
    assert settings.attachment_dir == Path(os.path.expanduser(path))
