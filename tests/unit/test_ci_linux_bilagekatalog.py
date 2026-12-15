"""Unit tests: the attachment directory's protection must not depend on the file system or the user.

On ext4/overlayfs (GitHub Actions, Docker) a new file often gets the same inode number
as one just deleted. Comparing only (st_dev, st_ino) is then not enough to
detect that the file was swapped between the check and the read.

In a container the tests often run as root, and then all symlinks are owned by root —
"owned by root" no longer tells the system's own symlinks apart from those of an unpacked zip.
"""
import os
from pathlib import Path

import pytest

from protonmail_mcp import attachments as att
from protonmail_mcp.attachments import AttachmentStore, load_for_sending

# As root no symlink at all is accepted (see test_..._when_running_as_root), so
# the tests that the system's symlinks still work apply only to other users.
not_root = pytest.mark.skipif(
    hasattr(os, "getuid") and os.getuid() == 0,
    reason="som root godtas inga symlänker på vägen till bilagekatalogen",
)

_INT_FIELDS = ("st_mode", "st_ino", "st_dev", "st_nlink", "st_uid", "st_gid", "st_size")


def stat_replace(st: os.stat_result, **changes) -> os.stat_result:
    """A copy of a stat result with changed fields (st_*_ns too)."""
    _, (seq, extra) = st.__reduce__()
    seq, extra = list(seq), dict(extra)
    for name, value in changes.items():
        if name in _INT_FIELDS:
            seq[_INT_FIELDS.index(name)] = value
        else:
            extra[name] = value
    return os.stat_result(seq, extra)


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "bilagor"
    root.mkdir(mode=0o700)
    return root


def _swap_after_check(store, monkeypatch, path, new_content, adjust=lambda checked, new: {}):
    """Swap the file after the check for a new file that (as on ext4) gets the same
    inode number. ``adjust`` can change more fields in the checked stat result."""
    checked = store._checked_file

    def swap(name):
        result = checked(name)
        path.unlink()
        path.write_bytes(new_content)
        new = os.lstat(path)
        changes = {"st_ino": new.st_ino, "st_dev": new.st_dev, **adjust(result.stat, new)}
        return result._replace(stat=stat_replace(result.stat, **changes))

    monkeypatch.setattr(store, "_checked_file", swap)


class TestInodeReuse:
    def test_new_file_with_reused_inode_and_other_size_is_not_sent(self, root, monkeypatch):
        (root / "a.txt").write_bytes(b"ofarlig")
        store = AttachmentStore(root)
        _swap_after_check(store, monkeypatch, root / "a.txt", b"ny fil med annat innehall")
        with pytest.raises(ValueError, match="ändrades"):
            load_for_sending(["a.txt"], store)

    def test_new_file_with_reused_inode_same_size_and_mtime_is_not_sent(
        self, root, monkeypatch
    ):
        # The same size and mtime (which can be set with utime) — only ctime, which
        # the user cannot set, differs
        (root / "a.txt").write_bytes(b"ofarlig")
        store = AttachmentStore(root)
        _swap_after_check(
            store, monkeypatch, root / "a.txt", b"FARLIG!",
            lambda old, new: {
                "st_size": new.st_size,
                "st_mtime_ns": new.st_mtime_ns,
                "st_ctime_ns": new.st_ctime_ns - 1,
            },
        )
        with pytest.raises(ValueError, match="ändrades"):
            load_for_sending(["a.txt"], store)

    def test_new_file_with_reused_inode_same_size_and_ctime_but_other_mtime_is_not_sent(
        self, root, monkeypatch
    ):
        (root / "a.txt").write_bytes(b"ofarlig")
        store = AttachmentStore(root)
        _swap_after_check(
            store, monkeypatch, root / "a.txt", b"FARLIG!",
            lambda old, new: {
                "st_size": new.st_size,
                "st_mtime_ns": new.st_mtime_ns - 1,
                "st_ctime_ns": new.st_ctime_ns,
            },
        )
        with pytest.raises(ValueError, match="ändrades"):
            load_for_sending(["a.txt"], store)

    def test_unchanged_file_is_still_sent(self, root):
        (root / "a.txt").write_bytes(b"ofarlig")
        [part] = load_for_sending(["a.txt"], AttachmentStore(root))
        assert part.get_filename() == "a.txt"
        assert part.get_content() == "ofarlig"


class TestRootOwnedSymlinks:
    """Symlinks on the way to the attachment directory are accepted only if they are the system's
    own: owned by root, in a directory only root or you can change, and
    only when the process is not root itself (then all symlinks it creates,
    or that an unpacked zip creates, are owned by root)."""

    @pytest.fixture
    def fake(self, monkeypatch):
        changes: dict = {}
        real_lstat = os.lstat

        def lstat(path, *a, **kw):
            st = real_lstat(path, *a, **kw)
            extra = changes.get(Path(path))
            return stat_replace(st, **extra) if extra else st

        monkeypatch.setattr(att.os, "lstat", lstat)
        return changes

    @pytest.fixture
    def via(self, tmp_path):
        (tmp_path / "real" / "bilagor").mkdir(mode=0o700, parents=True)
        (tmp_path / "real" / "bilagor" / "a.txt").write_text("x")
        (tmp_path / "dir").mkdir(mode=0o700)
        link = tmp_path / "dir" / "via"
        link.symlink_to(tmp_path / "real")
        return link

    @not_root
    def test_root_owned_symlink_in_private_directory_is_allowed(self, via, fake):
        fake[via] = {"st_uid": 0}
        store = AttachmentStore(via / "bilagor")
        assert store.resolve_existing("a.txt").name == "a.txt"

    def test_root_owned_symlink_is_rejected_when_running_as_root(
        self, via, fake, monkeypatch
    ):
        fake[via] = {"st_uid": 0}
        monkeypatch.setattr(att, "_current_uid", lambda: 0)
        with pytest.raises(ValueError, match="symlänk"):
            AttachmentStore(via / "bilagor").resolve_existing("a.txt")

    def test_root_owned_symlink_is_not_created_through_when_running_as_root(
        self, tmp_path, via, fake, monkeypatch
    ):
        fake[via] = {"st_uid": 0}
        monkeypatch.setattr(att, "_current_uid", lambda: 0)
        with pytest.raises(ValueError, match="symlänk"):
            AttachmentStore(via / "ny" / "bilagor").save("x.txt", b"1")
        assert not (tmp_path / "real" / "ny").exists()

    @pytest.mark.parametrize("mode", [0o777, 0o775, 0o757, 0o1777], ids=oct)
    def test_root_owned_symlink_in_directory_writable_by_others_is_rejected(
        self, via, fake, mode
    ):
        fake[via] = {"st_uid": 0}
        via.parent.chmod(mode)
        with pytest.raises(ValueError, match="symlänk"):
            AttachmentStore(via / "bilagor").resolve_existing("a.txt")

    def test_root_owned_symlink_in_directory_owned_by_someone_else_is_rejected(
        self, via, fake
    ):
        fake[via] = {"st_uid": 0}
        fake[via.parent] = {"st_uid": os.getuid() + 1}
        with pytest.raises(ValueError, match="symlänk"):
            AttachmentStore(via / "bilagor").resolve_existing("a.txt")

    @not_root
    def test_root_owned_symlink_in_root_owned_directory_is_allowed(self, via, fake):
        fake[via] = {"st_uid": 0}
        fake[via.parent] = {"st_uid": 0, "st_mode": 0o40755}
        store = AttachmentStore(via / "bilagor")
        assert store.resolve_existing("a.txt").name == "a.txt"
