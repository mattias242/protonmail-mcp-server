"""Fake Bridge for efterfix-slut: Proton's message id and emails that cannot be told apart.

Builds on LiveBridge (tests/efterfix_live_bridge.py) and adds:

- X-Pm-Internal-Id in the FETCH responses (Proton's own message id, the same in every view;
  verified live 2026-10-15 in INBOX, Sent, Trash, Spam and All Mail), and
  SEARCH HEADER X-Pm-Internal-Id (works live).
- ``put_twin``: ANOTHER Proton email with the same Message-ID, time and size.
  Such pairs exist live (two in Trash). The key is "<id>#tvilling-N", but
  the Message-Id header shows "<id>".
- gluon: UID COPY/MOVE to Trash or Drafts of an email that is already
  there deletes it permanently and gives NO with Code=2501 (like GluonBridge).
"""
from __future__ import annotations

from tests.efterfix_live_bridge import CODE_2501, LiveBridge
from tests.feat_etiketter_bridge import _is_label, _no, make_client as _make_client

_READD = ("Trash", "Drafts")


class SlutBridge(LiveBridge):
    internal_ids = True

    def __init__(self) -> None:
        super().__init__()
        self._twins = 0

    def put_twin(self, view: str, uid: str, message_id: str, *, all_mail_uid: str | None = None,
                 flags: tuple[str, ...] = ()) -> str:
        """Another email with the same Message-ID, time and size as message_id. Returns the key."""
        self._twins += 1
        key = f"{message_id}#tvilling-{self._twins}"
        self.put_mail(view, uid, key, all_mail_uid=all_mail_uid, flags=flags)
        return key

    def shown_message_id(self, key: str) -> str:
        return key.split("#", 1)[0]

    async def _uid(self, command: str, *args: str):
        cmd = command.upper()
        if cmd in ("COPY", "MOVE") and cmd not in self.refuse:
            target, view = self._name(args[1]), self.selected
            if target in _READD and not _is_label(view):
                present = [u for u in self._uid_set(args[0]) if u in self.views[view]]
                if any(self.views[view][u] in self.views[target].values() for u in present):
                    self.commands.append((f"UID {cmd}", *args))
                    for u in present:
                        mid = self.views[view][u]
                        if mid in self.views[target].values():
                            self._remove_everywhere(mid)
                    return _no(CODE_2501.replace("unlabel", "label"))
        return await super()._uid(command, *args)


def make_client(monkeypatch):
    imap, _ = _make_client(monkeypatch)
    bridge = SlutBridge()
    imap._client = bridge.client
    return imap, bridge
