"""Unit tests for the IMAP connection's life cycle: SELECT, LOGIN, timeouts and reconnection."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from protonmail_mcp.config import Settings
from protonmail_mcp.imap_client import IMAPClient

OK = SimpleNamespace(result="OK", lines=[])


def _mock_imap(state: str = "SELECTED") -> AsyncMock:
    """An aioimaplib.IMAP4 fake: asynchronous commands, a synchronous protocol (state, transport)."""
    m = AsyncMock()
    m.select.return_value = OK
    m.protocol = MagicMock()
    m.protocol.state = state
    return m


@pytest.fixture
def settings():
    return Settings(username="u@example.com", password="pw", _env_file=None)


@pytest.fixture
def client(settings):
    imap = IMAPClient(settings)
    imap._client = _mock_imap()
    return imap


SELECTING_CALLS = [
    ("list_messages", ("Finns-inte",)),
    ("get_message", ("Finns-inte", "1")),
    ("search_messages", ("Finns-inte",)),
    ("set_flags", ("Finns-inte", "1", r"(\Seen)", True)),
    ("move_message", ("Finns-inte", "1", "Archive")),
    ("delete_message", ("Finns-inte", "1")),
    ("get_message_headers", ("Finns-inte", "1")),
]


# ---------------------------------------------------------------------------
# K6: the SELECT response must be checked
# ---------------------------------------------------------------------------
class TestSelectChecked:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("method,args", SELECTING_CALLS)
    async def test_failed_select_raises_and_sends_nothing_more(self, client, method, args):
        imap = client._client
        imap.select.return_value = SimpleNamespace(result="NO", lines=[b"no such mailbox"])

        with pytest.raises(ValueError, match="Mappen finns inte.*Finns-inte"):
            await getattr(client, method)(*args)

        imap.uid.assert_not_called()
        imap.fetch.assert_not_called()
        imap.search.assert_not_called()
        imap.expunge.assert_not_called()

    @pytest.mark.asyncio
    async def test_failed_select_discards_connection(self, client):
        """Bridge stays in the previous mailbox after NO; the connection must not be reused."""
        imap = client._client
        imap.select.return_value = SimpleNamespace(result="NO", lines=[b"no such mailbox"])

        with pytest.raises(ValueError):
            await client.delete_message("Finns-inte", "1")

        assert client._client is None
        imap.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_successful_select_keeps_connection(self, client):
        imap = client._client
        # delete_message checks that the UID exists before UID MOVE
        imap.uid.return_value = SimpleNamespace(result="OK", lines=[b"1 FETCH (UID 1)"])
        await client.delete_message("INBOX", "1")
        assert client._client is imap
        imap.select.assert_awaited_once_with('"INBOX"')


# ---------------------------------------------------------------------------
# lifecycle-nonauth: a failed login must not lock the client
# ---------------------------------------------------------------------------
class TestLoginLifecycle:
    @pytest.fixture
    def fresh(self, settings):
        return IMAPClient(settings)

    @pytest.mark.asyncio
    async def test_login_no_raises_and_leaves_no_client(self, fresh):
        new = _mock_imap(state="NONAUTH")
        new.login.return_value = SimpleNamespace(result="NO", lines=[b"[AUTHENTICATIONFAILED] no such user"])
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            with pytest.raises(Exception, match="Inloggningen.*misslyckades"):
                await fresh.connect()
        assert fresh._client is None
        new.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_cancelled_login_leaves_no_client(self, fresh):
        new = _mock_imap(state="NONAUTH")
        new.login.side_effect = asyncio.CancelledError
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            with pytest.raises(asyncio.CancelledError):
                await fresh.connect()
        assert fresh._client is None
        new.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_login_timeout_has_message_and_leaves_no_client(self, fresh):
        new = _mock_imap(state="NONAUTH")
        new.login.side_effect = asyncio.TimeoutError
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            with pytest.raises((asyncio.TimeoutError, TimeoutError), match="inloggning"):
                await fresh.connect()
        assert fresh._client is None

    @pytest.mark.asyncio
    async def test_successful_login_sets_client(self, fresh):
        new = _mock_imap(state="AUTH")
        new.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            await fresh.connect()
        assert fresh._client is new

    @pytest.mark.asyncio
    async def test_ensure_connected_replaces_unauthenticated_client(self, client):
        """NOOP is allowed in NONAUTH, so NOOP alone cannot tell that the client is healthy."""
        old = _mock_imap(state="NONAUTH")
        client._client = old
        new = _mock_imap(state="AUTH")
        new.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            await client._ensure_connected()
        assert client._client is new
        old.protocol.transport.close.assert_called_once()


# ---------------------------------------------------------------------------
# uid-no-timeout: UID STORE/COPY/EXPUNGE must not hang with the lock taken
# ---------------------------------------------------------------------------
async def _never_answers(*_args, **_kwargs):
    await asyncio.Event().wait()


# (method, arguments, the command that hangs, the command the error is to name). The UID check
# (UID FETCH) answers, so that it really is the writing command that hangs (T2).
UID_WRITING_CALLS = [
    ("set_flags", ("INBOX", "1", r"(\Seen)", True), "store", "UID STORE"),
    ("move_message", ("INBOX", "1", "Archive"), "move", "UID MOVE"),
    ("delete_message", ("INBOX", "1"), "move", "UID MOVE"),
    ("delete_message", ("Trash", "1", True), "store", "UID STORE"),
    ("delete_message", ("Trash", "1", True), "expunge", "UID EXPUNGE"),
]


def _hangs_on(command):
    async def uid(cmd, *args):
        if cmd.lower() == command:
            await asyncio.Event().wait()
        if cmd.lower() == "fetch":
            return SimpleNamespace(result="OK", lines=[b"1 FETCH (UID 1)", b"FETCH completed"])
        return SimpleNamespace(result="OK", lines=[])
    return uid


class TestUidTimeout:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("method,args,hang,expected", UID_WRITING_CALLS)
    async def test_hanging_uid_command_times_out_and_discards_connection(
        self, client, method, args, hang, expected
    ):
        imap = client._client
        imap.uid.side_effect = _hangs_on(hang)
        client.uid_timeout = 0.05

        with pytest.raises((asyncio.TimeoutError, TimeoutError), match=expected):
            await asyncio.wait_for(getattr(client, method)(*args), 2)

        assert not client._lock.locked()
        assert client._client is None
        imap.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_cancelled_operation_discards_connection(self, client):
        """aioimaplib does not clear hanging commands on a cancellation; the connection is then unusable."""
        imap = client._client
        hanging = asyncio.Event()

        async def never_answers(*args, **kwargs):
            hanging.set()
            await _never_answers()

        imap.uid.side_effect = never_answers
        task = asyncio.ensure_future(client.set_flags("INBOX", "1", r"(\Seen)", True))
        # Cancel only when the command really hangs. With a fixed wait the
        # cancellation could on a slow machine arrive at the same time as NOOP answered, and then
        # asyncio.wait_for in Python < 3.12 swallows it (bpo-42130): the operation
        # carried on and failed after uid_timeout (30 s) with TimeoutError.
        await hanging.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert client._client is None
        imap.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_validation_error_keeps_connection(self, client):
        imap = client._client
        with pytest.raises(ValueError):
            await client.delete_message("INBOX", "1:*")
        assert client._client is imap


# ---------------------------------------------------------------------------
# reconnect-leak: the old connection must be closed
# ---------------------------------------------------------------------------
class TestNoLeakedConnections:
    @pytest.mark.asyncio
    async def test_reconnect_after_failed_noop_closes_old_transport(self, client):
        old = client._client
        old.noop.side_effect = ConnectionResetError
        new = _mock_imap(state="AUTH")
        new.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            await client._ensure_connected()
        assert client._client is new
        old.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_disconnect_closes_transport_when_logout_fails(self, client):
        old = client._client
        old.logout.side_effect = asyncio.TimeoutError
        await client.disconnect()
        assert client._client is None
        old.protocol.transport.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_disconnect_closes_transport_after_logout(self, client):
        old = client._client
        await client.disconnect()
        old.logout.assert_awaited_once()
        old.protocol.transport.close.assert_called_once()


# ---------------------------------------------------------------------------
# bridge-down-ux: a clear error at once, and a dead connection is detected without NOOP
# ---------------------------------------------------------------------------
class TestBridgeDown:
    @pytest.mark.asyncio
    async def test_refused_connection_gives_clear_error(self, settings):
        fresh = IMAPClient(settings)
        new = _mock_imap(state="STARTED")
        failed = asyncio.get_running_loop().create_future()
        failed.set_exception(ConnectionRefusedError(61, "Connection refused"))
        new._client_task = failed
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            with pytest.raises(ConnectionError, match=r"Kan inte nå ProtonMail Bridge på 127\.0\.0\.1:1143"):
                await fresh.connect()
        new.wait_hello_from_server.assert_not_awaited()
        assert fresh._client is None

    @pytest.mark.asyncio
    async def test_missing_greeting_gives_message(self, settings):
        fresh = IMAPClient(settings)
        new = _mock_imap(state="CONNECTED")
        new.wait_hello_from_server.side_effect = asyncio.TimeoutError
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            with pytest.raises(asyncio.TimeoutError, match="127.0.0.1:1143"):
                await fresh.connect()

    @pytest.mark.asyncio
    async def test_lost_connection_is_forgotten(self, settings):
        fresh = IMAPClient(settings)
        new = _mock_imap(state="AUTH")
        new.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new) as ctor:
            await fresh.connect()
        conn_lost_cb = ctor.call_args.kwargs["conn_lost_cb"]

        conn_lost_cb(ConnectionResetError())
        assert fresh._client is None

    @pytest.mark.asyncio
    async def test_old_connection_loss_does_not_drop_new_client(self, settings, client):
        first = _mock_imap(state="AUTH")
        first.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=first) as ctor:
            await client.connect()
        stale_cb = ctor.call_args.kwargs["conn_lost_cb"]
        replacement = _mock_imap()
        client._client = replacement

        stale_cb(None)
        assert client._client is replacement


# ---------------------------------------------------------------------------
# silent-not-found: STATUS and SEARCH must not hide errors
# ---------------------------------------------------------------------------
class TestNoSilentFailures:
    @pytest.mark.asyncio
    async def test_status_no_raises(self, client):
        client._client.status.return_value = SimpleNamespace(result="NO", lines=[b"no such mailbox"])
        with pytest.raises(ValueError, match="Mappen finns inte.*Finns-inte.*no such mailbox"):
            await client.get_mailbox_status("Finns-inte")

    @pytest.mark.asyncio
    async def test_status_ok_still_parsed(self, client):
        client._client.status.return_value = SimpleNamespace(
            result="OK", lines=[b'"INBOX" (MESSAGES 4 UNSEEN 1)', b"STATUS completed"]
        )
        assert await client.get_mailbox_status("INBOX") == {"messages": 4, "unseen": 1}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("result", ["NO", "BAD"])
    async def test_search_rejected_raises(self, client, result):
        client._client.search.return_value = SimpleNamespace(result=result, lines=[b"invalid search criteria"])
        with pytest.raises(ValueError, match="Sökningen misslyckades.*invalid search criteria"):
            # Ett giltigt datum: ogiltiga stoppas redan innan SEARCH (fix-sok, N1)
            await client.search_messages("INBOX", since="2026-01-01")
        client._client.fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_search_fetch_rejected_raises(self, client):
        client._client.search.return_value = SimpleNamespace(result="OK", lines=[b"1 2"])
        client._client.fetch.return_value = SimpleNamespace(result="NO", lines=[b"fetch failed"])
        with pytest.raises(ValueError, match="misslyckades"):
            await client.search_messages("INBOX")


# ---------------------------------------------------------------------------
# The state check reconnects only in known not-logged-in states
# ---------------------------------------------------------------------------
class TestStateCheck:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("state", ["STARTED", "CONNECTED", "NONAUTH", "LOGOUT"])
    async def test_not_logged_in_states_reconnect(self, client, state):
        old = client._client
        old.protocol.state = state
        new = _mock_imap(state="AUTH")
        new.login.return_value = OK
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4", return_value=new):
            await client._ensure_connected()
        assert client._client is new

    @pytest.mark.asyncio
    async def test_unknown_state_does_not_open_a_new_connection(self, settings):
        """A fake without a modelled state must not lead to a real connection to Bridge."""
        imap = IMAPClient(settings)
        imap._client = AsyncMock()
        with patch("protonmail_mcp.imap_client.aioimaplib.IMAP4") as ctor:
            await imap._ensure_connected()
        ctor.assert_not_called()
