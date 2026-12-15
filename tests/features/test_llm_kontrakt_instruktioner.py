"""BDD: the server instructions (MCPServer instructions) reach the client (llm-kontrakt)."""
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp.server import mcp
from tests import sdk_support as sdk

scenarios("llm_kontrakt_instruktioner.feature")


@when("a client connects to the server", target_fixture="instructions")
def connect():
    # What the client gets in the initialize response
    return sdk.init_options(mcp)["instructions"]


@then("the server should send instructions")
def has_instructions(instructions):
    assert instructions and instructions.strip()


@then(parsers.parse('the instructions should mention "{text}"'))
def mentions(instructions, text):
    assert text in instructions
