"""BDD: aioimaplib must not remove "* " in the middle of a LIST line (K2).

Runs the real aioimaplib against the fake Bridge over TCP
(tests/fix_imapkarna_fakeimap.py), since the bug is in the library's
parsing of the response line.
"""
import asyncio
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient
from tests.fix_imapkarna_fakeimap import FakeBridge

scenarios("efterfix_imap_stjarna_i_namn.feature")


@pytest.fixture
def tcp():
    loop = asyncio.new_event_loop()
    fake = FakeBridge()
    loop.run_until_complete(fake.start())
    settings = Settings(username="u@example.com", password="pw", imap_port=fake.port, _env_file=None)
    env = SimpleNamespace(loop=loop, fake=fake, client=IMAPClient(settings), errors=[])
    env.run = lambda coro: loop.run_until_complete(asyncio.wait_for(coro, 5))
    yield env
    loop.run_until_complete(env.client.disconnect())
    loop.run_until_complete(fake.stop())
    loop.close()


@given(parsers.parse('a real connection to a Bridge with the mailboxes "{a}", "{b}" and "{c}"'))
def bridge_with(tcp, a, b, c):
    for name in (a, b, c):
        tcp.fake.add_mailbox(name, ["Ett brev"])


@when("I list the mailboxes over the connection", target_fixture="names")
def list_folders(tcp):
    return [m["name"] for m in tcp.run(tcp.client.list_mailboxes())]


@when("I list the emails in every listed mailbox over the connection")
def list_each(tcp):
    for m in tcp.run(tcp.client.list_mailboxes()):
        try:
            tcp.run(tcp.client.list_messages(m["name"]))
        except ValueError as e:
            tcp.errors.append(str(e))


@then(parsers.parse('the mailboxes "{a}", "{b}" and "{c}" should be listed'))
def listed(names, a, b, c):
    assert sorted(names) == sorted([a, b, c])


@then(parsers.parse('no mailbox should be called "{name}"'))
def not_listed(names, name):
    assert name not in names


@then("every mailbox should be openable")
def all_open(tcp):
    assert tcp.errors == []
