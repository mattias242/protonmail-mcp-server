"""BDD: serverinstruktionerna (MCPServer instructions) når klienten (llm-kontrakt)."""
from pytest_bdd import parsers, scenarios, then, when

from protonmail_mcp.server import mcp
from tests import sdk_support as sdk

scenarios("llm_kontrakt_instruktioner.feature")


@when("a client connects to the server", target_fixture="instructions")
def connect():
    # Det klienten får i initialize-svaret
    return sdk.init_options(mcp)["instructions"]


@then("the server should send instructions")
def has_instructions(instructions):
    assert instructions and instructions.strip()


@then(parsers.parse('the instructions should mention "{text}"'))
def mentions(instructions, text):
    assert text in instructions
