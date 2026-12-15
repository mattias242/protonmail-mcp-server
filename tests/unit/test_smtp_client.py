"""Unit tests for SMTPClient – send_email()."""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import aiosmtplib
import pytest

from protonmail_mcp.config import Settings
from protonmail_mcp.smtp_client import SMTPClient, _build_message, _normalize_recipients

import ssl


@pytest.fixture
def settings() -> Settings:
    return Settings(
        username="user@proton.me",
        password="bridge-password",
        smtp_host="127.0.0.1",
        smtp_port=1026,
    )


@pytest.fixture
def mock_smtp():
    """Mock aiosmtplib.SMTP as async context manager."""
    smtp_instance = AsyncMock()
    smtp_instance.login = AsyncMock()
    # aiosmtplib returnerar (fel per mottagare, serversvar)
    smtp_instance.send_message = AsyncMock(return_value=({}, "OK"))

    smtp_cm = MagicMock()
    smtp_cm.__aenter__ = AsyncMock(return_value=smtp_instance)
    smtp_cm.__aexit__ = AsyncMock(return_value=False)

    with patch("protonmail_mcp.smtp_client.aiosmtplib.SMTP", return_value=smtp_cm) as smtp_cls:
        yield smtp_cls, smtp_instance


# -------------------------------------------------------------------
# _normalize_recipients()
# -------------------------------------------------------------------


def test_normalize_recipients_none():
    assert _normalize_recipients(None) == []


def test_normalize_recipients_string():
    assert _normalize_recipients("alice@example.com") == ["alice@example.com"]


def test_normalize_recipients_list():
    assert _normalize_recipients(["a@b.com", "c@d.com"]) == ["a@b.com", "c@d.com"]


# -------------------------------------------------------------------
# _build_message()
# -------------------------------------------------------------------


def test_build_message_plain():
    msg = _build_message(
        from_addr="sender@test.com",
        to_list=["alice@test.com"],
        subject="Test",
        body="Hello",
    )
    assert msg.get_content_type() == "text/plain"
    assert msg["From"] == "sender@test.com"
    assert msg["To"] == "alice@test.com"
    assert msg["Subject"] == "Test"


def test_build_message_html():
    msg = _build_message(
        from_addr="sender@test.com",
        to_list=["alice@test.com"],
        subject="HTML",
        body="Plain",
        body_html="<b>HTML</b>",
    )
    assert msg.get_content_type() == "multipart/alternative"
    parts = msg.get_payload()
    assert len(parts) == 2


def test_build_message_cc_and_reply_to():
    msg = _build_message(
        from_addr="sender@test.com",
        to_list=["alice@test.com"],
        subject="Test",
        body="Hi",
        cc_list=["cc@test.com"],
        reply_to="reply@test.com",
    )
    assert "cc@test.com" in msg["Cc"]
    assert msg["Reply-To"] == "reply@test.com"


def test_build_message_no_bcc_header():
    """_build_message should never include a Bcc header."""
    msg = _build_message(
        from_addr="sender@test.com",
        to_list=["alice@test.com"],
        subject="Test",
        body="Hi",
    )
    assert msg["Bcc"] is None


# -------------------------------------------------------------------
# to: str vs list
# -------------------------------------------------------------------


async def test_send_email_to_string(settings: Settings, mock_smtp):
    """to as a single string should send to that one recipient."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    result = await client.send_email(
        to="alice@example.com",
        subject="Hello",
        body="Hi Alice",
    )

    assert result is True
    smtp_instance.send_message.assert_awaited_once()
    call_kwargs = smtp_instance.send_message.call_args
    assert call_kwargs.kwargs["recipients"] == ["alice@example.com"]


async def test_send_email_to_list(settings: Settings, mock_smtp):
    """to as a list should send to all recipients."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    result = await client.send_email(
        to=["alice@example.com", "bob@example.com"],
        subject="Hello",
        body="Hi all",
    )

    assert result is True
    call_kwargs = smtp_instance.send_message.call_args
    recipients = call_kwargs.kwargs["recipients"]
    assert "alice@example.com" in recipients
    assert "bob@example.com" in recipients


# -------------------------------------------------------------------
# cc and bcc
# -------------------------------------------------------------------


async def test_send_email_with_cc_and_bcc(settings: Settings, mock_smtp):
    """cc and bcc should be in all_recipients, but bcc NOT in headers."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="Hello",
        body="Hi",
        cc="charlie@example.com",
        bcc="secret@example.com",
    )

    call_args = smtp_instance.send_message.call_args
    recipients = call_args.kwargs["recipients"]
    assert "alice@example.com" in recipients
    assert "charlie@example.com" in recipients
    assert "secret@example.com" in recipients

    # Verify the message object does NOT have Bcc header
    msg = call_args.args[0]
    assert msg["Bcc"] is None
    # But Cc header IS set
    assert "charlie@example.com" in msg["Cc"]


# -------------------------------------------------------------------
# body_html → multipart/alternative
# -------------------------------------------------------------------


async def test_send_email_with_html(settings: Settings, mock_smtp):
    """body_html should produce multipart/alternative."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="HTML mail",
        body="Plain text",
        body_html="<h1>HTML</h1>",
    )

    msg = smtp_instance.send_message.call_args.args[0]
    assert msg.get_content_type() == "multipart/alternative"
    parts = msg.get_payload()
    assert len(parts) == 2
    assert parts[0].get_content_type() == "text/plain"
    assert parts[1].get_content_type() == "text/html"


async def test_send_email_plain_only(settings: Settings, mock_smtp):
    """Without body_html, message should be a single text/plain part."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="Plain mail",
        body="Just text",
    )

    msg = smtp_instance.send_message.call_args.args[0]
    assert not msg.is_multipart()
    assert msg.get_content_type() == "text/plain"


# -------------------------------------------------------------------
# reply_to
# -------------------------------------------------------------------


async def test_send_email_with_reply_to(settings: Settings, mock_smtp):
    """reply_to should set Reply-To header."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="Reply test",
        body="Hi",
        reply_to="noreply@example.com",
    )

    msg = smtp_instance.send_message.call_args.args[0]
    assert msg["Reply-To"] == "noreply@example.com"


# -------------------------------------------------------------------
# login credentials
# -------------------------------------------------------------------


async def test_login_called_with_correct_credentials(settings: Settings, mock_smtp):
    """login() should be called with username and password from settings."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="Test",
        body="Test",
    )

    smtp_instance.login.assert_awaited_once_with("user@proton.me", "bridge-password")


# -------------------------------------------------------------------
# send_message recipients
# -------------------------------------------------------------------


async def test_send_message_called_with_all_recipients(settings: Settings, mock_smtp):
    """send_message() should receive all recipients (to + cc + bcc)."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    await client.send_email(
        to="alice@example.com",
        subject="Test",
        body="Test",
        cc=["charlie@example.com"],
        bcc=["secret@example.com"],
    )

    call_kwargs = smtp_instance.send_message.call_args
    recipients = call_kwargs.kwargs["recipients"]
    assert sorted(recipients) == sorted([
        "alice@example.com",
        "charlie@example.com",
        "secret@example.com",
    ])


# -------------------------------------------------------------------
# Privacy: recipient addresses must NOT be logged
# -------------------------------------------------------------------


async def test_recipient_addresses_not_logged(settings: Settings, mock_smtp, caplog):
    """Recipient email addresses must NOT appear in log output (BCC privacy)."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    with caplog.at_level(logging.DEBUG, logger="protonmail_mcp.smtp_client"):
        await client.send_email(
            to="alice@example.com",
            subject="Privacy test",
            body="Secret",
            cc="charlie@example.com",
            bcc="secret@example.com",
        )

    # The audit log (protonmail_mcp.audit) has the addresses deliberately;
    # the SMTP client's ordinary log must not have them
    log_text = "\n".join(r.getMessage() for r in caplog.records if r.name == "protonmail_mcp.smtp_client")
    assert "alice@example.com" not in log_text
    assert "charlie@example.com" not in log_text
    assert "secret@example.com" not in log_text
    # But number of recipients should be logged
    assert "3" in log_text or "3 mottagare" in log_text


# -------------------------------------------------------------------
# Error paths
# -------------------------------------------------------------------


async def test_send_email_smtp_exception(settings: Settings, mock_smtp):
    """An SMTPException in send_message is to bubble up."""
    smtp_cls, smtp_instance = mock_smtp
    smtp_instance.send_message = AsyncMock(
        side_effect=aiosmtplib.SMTPException("Server rejected")
    )
    client = SMTPClient(settings)

    with pytest.raises(aiosmtplib.SMTPException, match="Server rejected"):
        await client.send_email(
            to="alice@example.com",
            subject="Fail",
            body="This should fail",
        )


async def test_send_email_login_failure(settings: Settings, mock_smtp):
    """An SMTPAuthenticationError in login is to bubble up."""
    smtp_cls, smtp_instance = mock_smtp
    smtp_instance.login = AsyncMock(
        side_effect=aiosmtplib.SMTPAuthenticationError(535, "Authentication failed")
    )
    client = SMTPClient(settings)

    with pytest.raises(aiosmtplib.SMTPAuthenticationError):
        await client.send_email(
            to="alice@example.com",
            subject="Auth fail",
            body="Login error",
        )


def test_build_message_empty_to_list():
    """_build_message with an empty to_list sets no To header (an empty one is invalid)."""
    msg = _build_message(
        from_addr="sender@test.com",
        to_list=[],
        subject="Empty",
        body="No recipients",
    )
    assert msg["To"] is None


# -------------------------------------------------------------------
# Header injection protection
# -------------------------------------------------------------------


async def test_send_email_rejects_crlf_in_subject(settings: Settings, mock_smtp):
    """A subject with \\n is to give a ValueError."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    with pytest.raises(ValueError, match="radbrytningar"):
        await client.send_email(
            to="alice@example.com",
            subject="Bad\nSubject",
            body="Test",
        )


async def test_send_email_rejects_crlf_in_to(settings: Settings, mock_smtp):
    """A To address with \\r\\n is to give a ValueError."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    with pytest.raises(ValueError, match="CRLF"):
        await client.send_email(
            to="evil@example.com\r\nBcc: victim@example.com",
            subject="Test",
            body="Test",
        )


async def test_send_email_rejects_invalid_email(settings: Settings, mock_smtp):
    """An invalid email address is to give a ValueError."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    with pytest.raises(ValueError, match="Ogiltig e-postadress"):
        await client.send_email(
            to="not-an-email",
            subject="Test",
            body="Test",
        )


async def test_validate_subject_too_long(settings: Settings, mock_smtp):
    """An unreasonably long subject (over the sanity limit) is to give a ValueError."""
    smtp_cls, smtp_instance = mock_smtp
    client = SMTPClient(settings)

    with pytest.raises(ValueError, match="för lång"):
        await client.send_email(
            to="alice@example.com",
            subject="A" * 10_001,
            body="Test",
        )


# -------------------------------------------------------------------
# SSL cert pinning
# -------------------------------------------------------------------


def test_ssl_cert_none_when_verify_ssl_false():
    """verify_ssl=False → CERT_NONE."""
    s = Settings(
        username="user@proton.me",
        password="pw",
        verify_ssl=False,
    )
    client = SMTPClient(s)
    assert client._ssl_ctx.verify_mode == ssl.CERT_NONE


def test_ssl_cert_required_when_ca_cert_provided(tmp_path):
    """verify_ssl=True + smtp_ca_cert → CERT_REQUIRED + load_verify_locations anropad."""
    # Create a dummy CA file (it does not need to be valid to test that it is loaded)
    ca_file = tmp_path / "bridge.pem"
    ca_file.write_text("dummy")

    s = Settings(
        username="user@proton.me",
        password="pw",
        verify_ssl=True,
        smtp_ca_cert=str(ca_file),
    )
    with patch("ssl.SSLContext.load_verify_locations") as mock_load:
        client = SMTPClient(s)
        assert client._ssl_ctx.verify_mode == ssl.CERT_REQUIRED
        mock_load.assert_called_once_with(cafile=str(ca_file))


def test_ssl_default_when_verify_ssl_true_no_ca():
    """verify_ssl=True, ingen ca_cert → CERT_REQUIRED."""
    s = Settings(
        username="user@proton.me",
        password="pw",
        verify_ssl=True,
    )
    client = SMTPClient(s)
    assert client._ssl_ctx.verify_mode == ssl.CERT_REQUIRED
