"""BDD steps for feat_bilagor_hamta.feature (the tool get_attachment)."""
import asyncio
import base64
import hashlib
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from protonmail_mcp.tools.attachments import get_attachment
from tests.feat_bilagor_support import (  # noqa: F401
    attachment_env,
    base64_part,
    multipart,
    raw_message,
    text_part,
)

scenarios("feat_bilagor_hamta.feature")

FILES = {
    "faktura.pdf": ("application/pdf", b"%PDF-1.4 faktura\x00\x01\x02"),
    "anteckning.txt": ("text/plain; charset=iso-8859-1", "Räksmörgås på fredag".encode("latin-1")),
}


@pytest.fixture
def state():
    return {"mailbox": {}}


@pytest.fixture
def root(attachment_env):
    return attachment_env[0]


@pytest.fixture
def ctx(state):
    ctx = MagicMock()
    app = ctx.request_context.lifespan_context
    app.imap = AsyncMock()

    async def get_message(folder, uid):
        return state["mailbox"].get((folder, uid))

    app.imap.get_message.side_effect = get_message
    return ctx


@given(parsers.parse(
    'an email with UID "{uid}" in "{folder}" with a body and the attachments "{first}" and "{second}"'
))
def message_with_files(state, uid, folder, first, second):
    parts = [text_part()]
    for name in (first, second):
        ctype, data = FILES[name]
        parts.append(base64_part(ctype, f'; filename="{name}"', data))
    state["mailbox"][(folder, uid)] = raw_message(multipart(*parts))
    state["data"] = {name: FILES[name][1] for name in (first, second)}


@given(parsers.parse('an email with UID "{uid}" in "{folder}" with an attachment called "{name}"'))
def message_with_evil_name(state, uid, folder, name):
    data = b"export EVIL=1"
    state["mailbox"][(folder, uid)] = raw_message(
        multipart(text_part(), base64_part("application/octet-stream", f'; filename="{name}"', data))
    )
    state["data"] = {"zshrc": data}


@given(parsers.parse("the limit for direct reading is {limit:d} bytes"))
def inline_limit(monkeypatch, limit):
    from protonmail_mcp.config import get_settings

    monkeypatch.setenv("PROTONMAIL_ATTACHMENT_MAX_INLINE_BYTES", str(limit))
    get_settings.cache_clear()


def _fetch(ctx, state, uid, folder, index, save):
    try:
        state["result"] = asyncio.run(
            get_attachment(ctx, uid=uid, mailbox=folder, index=index, save=save)
        )
    except ValueError as exc:
        state["error"] = exc


@when(parsers.parse('I fetch attachment {index:d} from the email "{uid}" in "{folder}"'))
def fetch_save(ctx, state, root, index, uid, folder):
    _fetch(ctx, state, uid, folder, index, True)


@when(parsers.parse('I fetch attachment {index:d} from the email "{uid}" in "{folder}" without saving'))
def fetch_inline(ctx, state, root, index, uid, folder):
    _fetch(ctx, state, uid, folder, index, False)


@then(parsers.parse('the file "{name}" should exist in the attachment directory with the attachment\'s content'))
def saved_file(root, state, name):
    path = root / name
    assert path.is_file()
    original = name.replace(" (1)", "")
    assert path.read_bytes() == state["data"][original]


@then(parsers.parse('the response should give the path, the size, the type "{ctype}" and sha256'))
def save_result(root, state, ctype):
    result = state["result"]
    data = Path(result["path"]).read_bytes()
    assert Path(result["path"]).parent == root.resolve()
    assert result["size"] == len(data)
    assert result["content_type"] == ctype
    assert result["sha256"] == hashlib.sha256(data).hexdigest()
    assert result["mailbox"] == "INBOX" and result["uid"] == "42" and result["index"] == 0


@then("the response should contain the attachment base64-encoded")
def inline_base64(state):
    result = state["result"]
    assert result["encoding"] == "base64"
    assert base64.b64decode(result["content"]) == state["data"]["faktura.pdf"]
    assert "path" not in result


@then("nothing should have been saved in the attachment directory")
def nothing_saved(root):
    assert not root.exists() or not any(root.iterdir())


@then(parsers.parse('the response should contain the text "{text}"'))
def inline_text(state, text):
    assert state["result"]["encoding"] == "text"
    assert state["result"]["content"] == text


@then(parsers.parse('the fetch should be rejected with an error that mentions "{text}"'))
def rejected(state, text):
    assert "result" not in state
    assert text in str(state["error"])


@then("nothing should have been written outside the attachment directory")
def nothing_outside(root):
    parent = root.parent
    assert {p for p in parent.rglob("*") if p.is_file()} == {
        p for p in root.rglob("*") if p.is_file()
    }
