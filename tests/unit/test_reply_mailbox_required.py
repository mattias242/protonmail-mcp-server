"""reply_to_email and forward_email send to real recipients based on a
UID. UIDs apply per mailbox, so the mailbox must be given — an INBOX default would
let a UID from Starred or a label reply to an entirely different email."""
import pytest

from protonmail_mcp.server import mcp
from protonmail_mcp.tools import reply  # noqa: F401  (registrerar verktygen)
from tests import sdk_support as sdk


@pytest.mark.parametrize("tool_name", ["reply_to_email", "forward_email"])
async def test_mailbox_is_required(tool_name):
    tools = {t.name: t for t in await mcp.list_tools()}
    schema = sdk.wire(tools[tool_name])["inputSchema"]
    assert "mailbox" in schema["required"]
    assert "default" not in schema["properties"]["mailbox"]
