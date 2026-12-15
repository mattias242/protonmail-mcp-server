"""BDD steps for ci_linux_bilagekatalog.feature.

ext4 and overlayfs (GitHub Actions, Docker) often reuse the inode number
at once when a file is deleted and a new one created, and in a container the tests
often run as root. Both are simulated here so that the scenarios behave the same on
every file system and for every user.
"""
import os
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp import attachments as att

scenarios("ci_linux_bilagekatalog.feature")


@pytest.fixture
def state():
    return {}


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "bilagor"
    root.mkdir(mode=0o700)
    return root


@pytest.fixture
def store(root, state):
    """The attachment directory in use — directly, or via a symlink (step below)."""
    return state.setdefault("store", att.AttachmentStore(root))


@pytest.fixture
def root_owned(monkeypatch):
    """Paths whose lstat is to look owned by root (uid 0)."""
    paths: set[Path] = set()
    real_lstat = os.lstat

    def lstat(path, *a, **kw):
        st = real_lstat(path, *a, **kw)
        if Path(path) in paths:
            _, (seq, extra) = st.__reduce__()
            seq = list(seq)
            seq[4] = 0  # st_uid
            return os.stat_result(seq, extra)
        return st

    monkeypatch.setattr(att.os, "lstat", lstat)
    return paths


@given(parsers.parse('an attachment directory with the file "{name}"'))
def root_with_file(root, name):
    (root / name).write_bytes(b"%PDF-1.4 offert")


def _reuse_inode(checked, path):
    """Like ext4: the new file gets the same (st_dev, st_ino) as the checked one."""
    new = os.lstat(path)
    _, (seq, extra) = checked.stat.__reduce__()
    seq = list(seq)
    seq[1], seq[2] = new.st_ino, new.st_dev  # st_ino, st_dev
    return checked._replace(stat=os.stat_result(seq, extra))


@given(parsers.parse(
    '"{name}" is swapped after the check for a new file that reuses the inode number'
))
def swapped_with_reused_inode(root, store, monkeypatch, name):
    checked = store._checked_file

    def swap(given_name):
        result = checked(given_name)
        (root / name).unlink()
        (root / name).write_bytes(b"helt annat innehall, och langre")
        return _reuse_inode(result, root / name)

    monkeypatch.setattr(store, "_checked_file", swap)


@given("the server runs as root")
def running_as_root(monkeypatch):
    monkeypatch.setattr(att, "_current_uid", lambda: 0)


@given("the server does not run as root")
def not_running_as_root():
    if hasattr(os, "getuid") and os.getuid() == 0:
        pytest.skip("som root godtas inga symlänker på vägen till bilagekatalogen")


@given(parsers.parse('the attachment directory is reached via the symlink "{link}" owned by root'))
def root_via_root_owned_symlink(tmp_path, root, state, root_owned, link):
    assert "store" not in state
    path = tmp_path / link
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.symlink_to(tmp_path)
    root_owned.add(path)
    state["store"] = att.AttachmentStore(path / root.name)


@given(parsers.parse('the directory "{name}" has mode 777'))
def directory_world_writable(tmp_path, name):
    (tmp_path / name).chmod(0o777)


@when(parsers.parse('I try to send "{name}" as an attachment'))
def send(state, store, name):
    try:
        state["parts"] = att.load_for_sending([name], store)
    except ValueError as exc:
        state["error"] = exc


@then(parsers.parse('the send should be rejected with an error that mentions "{text}"'))
def rejected(state, text):
    assert "parts" not in state, "bilagan byggdes"
    assert text in str(state["error"])


@then(parsers.parse('an attachment with the name "{name}" should have been built'))
def built(state, name):
    assert "error" not in state, state.get("error")
    [part] = state["parts"]
    assert part.get_filename() == name
