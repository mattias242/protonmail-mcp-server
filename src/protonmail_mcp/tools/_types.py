from typing import Annotated, Any

from pydantic import AfterValidator, Field, WithJsonSchema, WrapValidator

from ..attachments import MAX_SEND_FILES

# Optional string parameter that the SDK (MCPServer) does not JSON-parse.
#
# The SDK's pre_parse_json runs json.loads on string values for every parameter
# whose annotation is not exactly `str`. With `str | None` the string "null"
# therefore becomes None, and "[1]" a list. Here the annotation is `str`, so the
# string is left untouched, while an explicit JSON null is let through as None and
# the schema still shows string|null. Used as `param: OptionalStr = None`.
OptionalStr = Annotated[
    str,
    WrapValidator(lambda value, handler: None if value is None else handler(value)),
    WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]}),
]

# Mailbox names in every tool (mailbox, target_mailbox and the names in
# create/delete/rename_folder). The same limits as imap_client validates
# (1–255 characters), visible in the schema. The annotation is `str`, so the
# SDK does not JSON-parse the value.
Mailbox = Annotated[str, Field(min_length=1, max_length=255)]


def _one_to_list(value: Any) -> Any:
    return [value] if isinstance(value, str) else value


_FileName = Annotated[str, Field(min_length=1)]

# Files to attach: a file name as a string, or a list of at most
# MAX_SEND_FILES. A single string becomes a list with one element, as to/cc/bcc
# take a string or a list.
AttachmentArg = Annotated[
    _FileName | Annotated[list[_FileName], Field(max_length=MAX_SEND_FILES)] | None,
    AfterValidator(_one_to_list),
]
