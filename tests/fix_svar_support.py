"""Test helpers for fix-svar: captures the SMTP traffic without a network.

The real SMTPClient is used, but aiosmtplib.SMTP is replaced by a fake that
stores the message and the recipient list. The message is serialised with the same
code aiosmtplib uses (flatten_message) and parsed back, so that the
tests see exactly what would have gone out on the wire.
"""
from __future__ import annotations

import email
import email.policy
from contextlib import contextmanager
from email.message import EmailMessage, Message
from unittest.mock import AsyncMock, MagicMock, patch

import aiosmtplib
from aiosmtplib.email import flatten_message

from protonmail_mcp.config import Settings
from protonmail_mcp.smtp_client import SMTPClient

KONTO = "me@proton.me"


def make_settings(username: str = KONTO) -> Settings:
    return Settings(username=username, password="pw", _env_file=None)


def make_client(username: str = KONTO) -> SMTPClient:
    return SMTPClient(make_settings(username))


class CapturedSMTP:
    """Stores what is sent and can be made to refuse single recipients."""

    def __init__(self) -> None:
        self.sent: list[tuple[Message, list[str]]] = []
        # address -> (code, message) for recipients the server is to refuse
        self.refused: dict[str, tuple[int, str]] = {}

    async def send_message(self, message, recipients=None, **_kwargs):
        recipients = list(recipients or [])
        errors = {
            r: aiosmtplib.SMTPResponse(*self.refused[r])
            for r in recipients
            if r in self.refused
        }
        if errors and len(errors) == len(recipients):
            raise aiosmtplib.SMTPRecipientsRefused(
                [
                    aiosmtplib.SMTPRecipientRefused(resp.code, resp.message, r)
                    for r, resp in errors.items()
                ]
            )
        self.sent.append((message, recipients))
        return errors, "OK"

    @property
    def message(self) -> Message:
        return self.sent[-1][0]

    @property
    def recipients(self) -> list[str]:
        return self.sent[-1][1]

    @property
    def raw(self) -> bytes:
        return flatten_message(self.message)

    @property
    def parsed(self) -> EmailMessage:
        return email.message_from_bytes(self.raw, policy=email.policy.default)


@contextmanager
def capture_smtp():
    captured = CapturedSMTP()
    instance = MagicMock()
    instance.login = AsyncMock()
    instance.send_message = AsyncMock(side_effect=captured.send_message)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=instance)
    cm.__aexit__ = AsyncMock(return_value=False)
    with patch("protonmail_mcp.smtp_client.aiosmtplib.SMTP", return_value=cm):
        yield captured


def header_addresses(msg: EmailMessage, name: str) -> list[tuple[str, str]]:
    """(display_name, addr_spec) for all addresses in a header."""
    header = msg[name]
    if header is None:
        return []
    return [(a.display_name, a.addr_spec) for a in header.addresses]
