from typing import Annotated, Any

from pydantic import BeforeValidator, Field

from ..imap_bulk import MAX_UIDS


def _number_to_str(value: Any) -> Any:
    # Clients sometimes send UIDs as numbers (42 or [1, 5]); the value itself is
    # then validated in imap_client/imap_bulk with Swedish error messages
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return value


Uid = Annotated[str, BeforeValidator(_number_to_str)]

# One UID as a string, or a list of 1–100 UIDs from the same mailbox.
# The annotation is not `str`, so the SDK JSON-parses a string that looks like
# a list ('["1", "5"]') — that is intended; "42" stays the string "42".
UidArg = Annotated[
    Uid | Annotated[list[Uid], Field(min_length=1, max_length=MAX_UIDS)],
    BeforeValidator(_number_to_str),
    Field(description=(
        "Mejlets UID i mailbox, eller en lista med upp till 100 UID:n ur samma mailbox. "
        'Med en lista blir svaret {"ok": [UID, ...], "failed": [{"uid": ..., "error": ...}]}.'
    )),
]
