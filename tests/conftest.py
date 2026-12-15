"""Shared fixtures for all tests."""
import asyncio.base_events

import pytest

# Bridge's default ports (IMAP, SMTP). Unit and BDD tests must never reach
# them: a mock that falls through would otherwise log in to the real Bridge.
_BRIDGE_PORTS = {1143, 1026}


@pytest.fixture(autouse=True)
def _block_bridge_ports(request, monkeypatch):
    if request.node.get_closest_marker("integration"):
        return
    original = asyncio.base_events.BaseEventLoop.create_connection

    async def guarded(self, protocol_factory, host=None, port=None, *args, **kwargs):
        if port in _BRIDGE_PORTS:
            raise ConnectionRefusedError(
                f"Anslutning till {host}:{port} är blockerad i tester (ej integration)"
            )
        return await original(self, protocol_factory, host, port, *args, **kwargs)

    monkeypatch.setattr(asyncio.base_events.BaseEventLoop, "create_connection", guarded)


@pytest.fixture
def sample_raw_email():
    """A minimal RFC822 message for parser tests."""
    return (
        "From: sender@example.com\r\n"
        "To: recipient@example.com\r\n"
        "Subject: Test subject\r\n"
        "Date: Sun, 16 Mar 2026 10:00:00 +0100\r\n"
        "Message-ID: <test-id@example.com>\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        "\r\n"
        "Hello world!\r\n"
    ).encode("utf-8")


@pytest.fixture
def sample_html_email():
    """An email with an HTML body only."""
    return (
        "From: sender@example.com\r\n"
        "To: recipient@example.com\r\n"
        "Subject: HTML mail\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        "\r\n"
        "<html><body><p>Hello!</p></body></html>\r\n"
    ).encode("utf-8")


@pytest.fixture
def sample_multipart_email():
    """An email with plain + HTML."""
    return (
        "From: sender@example.com\r\n"
        "To: a@b.com, c@d.com\r\n"
        "Cc: e@f.com\r\n"
        "Subject: Multipart\r\n"
        "MIME-Version: 1.0\r\n"
        'Content-Type: multipart/alternative; boundary="boundary"\r\n'
        "\r\n"
        "--boundary\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        "\r\n"
        "Plain text\r\n"
        "--boundary\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        "\r\n"
        "<p>HTML</p>\r\n"
        "--boundary--\r\n"
    ).encode("utf-8")
