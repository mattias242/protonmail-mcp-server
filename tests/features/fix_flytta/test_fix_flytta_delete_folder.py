"""BDD: delete_folder refuses to delete a folder that is not empty, except with force."""
from pytest_bdd import given, parsers, scenarios, when

from protonmail_mcp.tools.folders import delete_folder

from .conftest import run_tool

scenarios("fix_flytta_delete_folder.feature")


@given(parsers.parse('the folder "{name}" exists and is empty'))
def empty_folder(bridge, name):
    bridge.mailboxes[name] = set()


@when(parsers.parse('I delete the folder "{name}"'))
def delete(mock_ctx, bridge, name):
    run_tool(bridge, delete_folder(mock_ctx, name=name))


@when(parsers.parse('I delete the folder "{name}" with force'))
def delete_force(mock_ctx, bridge, name):
    run_tool(bridge, delete_folder(mock_ctx, name=name, force=True))
