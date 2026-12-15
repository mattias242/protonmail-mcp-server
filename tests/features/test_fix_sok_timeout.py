"""BDD tests: the IMAP timeout is configurable (fix-sok, N8)."""
from pytest_bdd import scenarios, given, when, then, parsers

from protonmail_mcp.config import Settings

scenarios("fix_sok_timeout.feature")


@given("no IMAP timeout is set")
def no_timeout(monkeypatch):
    monkeypatch.delenv("PROTONMAIL_IMAP_TIMEOUT", raising=False)


@given(parsers.parse('PROTONMAIL_IMAP_TIMEOUT is "{value}"'))
def timeout_set(monkeypatch, value):
    monkeypatch.setenv("PROTONMAIL_IMAP_TIMEOUT", value)


@when("the settings are read", target_fixture="settings")
def read_settings(monkeypatch):
    monkeypatch.setenv("PROTONMAIL_USERNAME", "user")
    monkeypatch.setenv("PROTONMAIL_PASSWORD", "pass")
    return Settings(_env_file=None)


@then(parsers.parse("the IMAP timeout should be {seconds:d} seconds"))
def timeout_is(settings, seconds):
    assert settings.imap_timeout == seconds


@when("the IMAP client is created", target_fixture="client")
def create_client(monkeypatch):
    from protonmail_mcp.imap_client import IMAPClient
    return IMAPClient(read_settings(monkeypatch))


@then(parsers.parse("the client's command timeout should be {seconds:d} seconds"))
def client_timeout(client, seconds):
    assert client.timeout == seconds


@then(parsers.parse("the client's timeout for UID commands should be {seconds:d} seconds"))
def client_uid_timeout(client, seconds):
    assert client.uid_timeout == seconds
