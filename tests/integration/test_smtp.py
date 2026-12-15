"""Integration tests for SMTPClient against a real ProtonMail Bridge."""

import os

import pytest

from protonmail_mcp.config import get_settings

# The test sends a real email — run it only when explicitly asked for,
# not on an ordinary `pytest -m integration` (which otherwise only reads).
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("PROTONMAIL_ALLOW_SEND") != "1",
        reason="Skickar ett riktigt mejl — sätt PROTONMAIL_ALLOW_SEND=1 för att köra",
    ),
]


async def test_send_email_to_self(smtp_client):
    """Send a test message to yourself via Bridge."""
    settings = get_settings()
    result = await smtp_client.send_email(
        to=settings.username,  # always to your own address, never hard-coded
        subject="Integration test - protonmail-mcp",
        body="Detta är ett automatiserat integrationstest.",
    )
    assert result is True
