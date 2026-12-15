"""Fake Bridge for efterfix-live: behaviour the live test against the real Bridge showed.

Builds on LabelBridge (tests/feat_etiketter_bridge.py) and adds:

- Permanent deletion in Trash/Drafts (UID EXPUNGE on the \\Deleted UIDs) removes
  the email entirely, from every view including All Mail — as when Bridge calls
  DeleteMessage.
- ``no_then_vanish``: Bridge answers NO to UID EXPUNGE in a view (as "failed to
  unlabel messages: Message does not exist (Code=2501)") but the emails still
  disappear from the view a few SELECTs later, when Bridge has fetched the events from Proton
  (every 20–40 seconds). As in Bridge's connector.go
  (removeMessagesFromMailboxWithUnlabelCallOnFolders): UnlabelMessages for
  the whole batch, and on the error return BEFORE DeleteMessage. Emails in ``phantoms``
  (already deleted in Proton — those that give 2501) disappear entirely; all others,
  ordinary emails as well as drafts, only lose the view and remain in All Mail without a folder
  (orphaned). Live it was seen for a draft; for ordinary emails it follows from
  the Bridge code, which makes no exception for drafts.
- \\Flagged is removed at once, but the email stays in the Starred view until it
  is removed from there (the Starred view is updated only at the next event).
"""
from __future__ import annotations

from tests.feat_etiketter_bridge import LabelBridge, _no, _ok, make_client as _make_client

CODE_2501 = "failed to unlabel messages: Message does not exist (Code=2501, Status=0)"


class LiveBridge(LabelBridge):
    def __init__(self) -> None:
        super().__init__()
        # view -> (number of SELECTs before the emails disappear, how many EXPUNGEs are refused)
        self.no_then_vanish: dict[str, list[int]] = {}
        self._pending: list[tuple[str, list[str], int]] = []  # (vy, uid:n, SELECT kvar)
        self.orphans: set[str] = set()  # Message-IDs of orphaned emails
        self.phantoms: set[str] = set()  # already deleted in Proton, but still visible in the view

    def put_mail(self, view: str, uid: str, message_id: str, *, draft: bool = False,
                 all_mail_uid: str | None = None, flags: tuple[str, ...] = ()) -> None:
        """The email in the view and (if all_mail_uid is given) in All Mail."""
        self.put(view, uid, message_id)
        msg_flags = self.messages[message_id]["flags"]
        msg_flags.update(flags)
        if draft:
            msg_flags.add("\\Draft")
        if all_mail_uid:
            self.put("All Mail", all_mail_uid, message_id)

    def _remove_everywhere(self, message_id: str) -> None:
        for view, uids in self.views.items():
            for uid, mid in list(uids.items()):
                if mid == message_id:
                    self._detach(view, uid)

    async def _select(self, quoted: str):
        name = self._name(quoted)
        still: list[tuple[str, list[str], int]] = []
        for view, uids, left in self._pending:
            if view == name and left <= 1:
                for uid in uids:
                    mid = self.views[view].get(uid)
                    if mid is None:
                        continue
                    if mid in self.phantoms:
                        self._remove_everywhere(mid)
                    else:
                        # Loses its place but is not deleted: stays in All Mail
                        self._detach(view, uid)
                        self.orphans.add(mid)
            elif view == name:
                still.append((view, uids, left - 1))
            else:
                still.append((view, uids, left))
        self._pending = still
        return await super()._select(quoted)

    async def _uid(self, command: str, *args: str):
        cmd = command.upper()
        view = self.selected
        if cmd == "EXPUNGE" and cmd not in self.refuse:
            uids = [u for u in self._uid_set(args[0]) if u in self.views[view] and (view, u) in self.deleted]
            rule = self.no_then_vanish.get(view)
            if rule and rule[1] > 0:
                rule[1] -= 1
                self.commands.append((f"UID {cmd}", *args))
                self._pending.append((view, uids, rule[0]))
                return _no(CODE_2501)
            if view in ("Trash", "Drafts"):
                self.commands.append((f"UID {cmd}", *args))
                for u in uids:
                    self._remove_everywhere(self.views[view][u])
                return _ok()
        return await super()._uid(command, *args)


def make_client(monkeypatch):
    imap, _ = _make_client(monkeypatch)
    bridge = LiveBridge()
    imap._client = bridge.client
    return imap, bridge
