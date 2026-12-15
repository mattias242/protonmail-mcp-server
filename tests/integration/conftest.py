"""Fixtures for integration tests against a real ProtonMail Bridge."""

import os
from pathlib import Path

import pytest

from protonmail_mcp.config import get_settings
from protonmail_mcp.imap_client import IMAPClient
from protonmail_mcp.smtp_client import SMTPClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = Path(__file__).resolve().parent


def _env_available() -> bool:
    """Bridge configuration exists: .env in the project root or PROTONMAIL_* variables."""
    if (PROJECT_ROOT / ".env").is_file():
        return True
    return bool(os.environ.get("PROTONMAIL_USERNAME") and os.environ.get("PROTONMAIL_PASSWORD"))


skip_without_env = pytest.mark.skip(
    reason="Kräver Bridge-konfiguration (.env eller PROTONMAIL_USERNAME/PASSWORD)",
)


# pytestmark in a conftest.py does not apply to the tests in the directory. Therefore
# every test here under tests/integration is marked as integration, so that
# addopts "-m 'not integration'" in pyproject.toml deselects it even if
# the test file has no pytestmark of its own. tryfirst: before the marker filter.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    available = _env_available()
    for item in items:
        if INTEGRATION_DIR not in Path(item.path).resolve().parents:
            continue
        item.add_marker(pytest.mark.integration)
        if not available:
            item.add_marker(skip_without_env)


@pytest.fixture
async def imap_client():
    """Connects an IMAPClient, yields it, and disconnects."""
    # Clear the lru_cache so that .env is read again
    get_settings.cache_clear()
    settings = get_settings()
    client = IMAPClient(settings)
    await client.connect()
    yield client
    await client.disconnect()


@pytest.fixture
def smtp_client():
    """Creates an SMTPClient (it connects per send_email call)."""
    get_settings.cache_clear()
    settings = get_settings()
    return SMTPClient(settings)
