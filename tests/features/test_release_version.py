"""BDD: the version is given in pyproject.toml and matches everywhere (release)."""
import asyncio
from importlib.metadata import version as package_version

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests import release_support as rel
from tests import sdk_support as sdk
from tests.llm_kontrakt_support import client_session

scenarios("release_version.feature")


@pytest.fixture
def context():
    return {}


@given("the version in pyproject.toml")
def pyproject(context):
    context["version"] = rel.pyproject_version()


@given("CHANGELOG.md")
def changelog(context):
    context["changelog"] = rel.CHANGELOG.read_text(encoding="utf-8")


@given("README.md")
def readme(context):
    context["readme"] = rel.README.read_text(encoding="utf-8")


@when("an MCP client connects to the server")
def connect(context, monkeypatch):
    async def run():
        async with client_session(monkeypatch) as session:
            return sdk.init_info(session)

    context["init"] = asyncio.run(run())


@then(parsers.parse('serverInfo should have the name "{name}"'))
def server_name(context, name):
    assert context["init"]["serverInfo"]["name"] == name


@then("serverInfo should have the version from pyproject.toml, not the MCP library's")
def server_version(context):
    reported = context["init"]["serverInfo"]["version"]
    assert reported == context["version"], (
        f"serverInfo.version är {reported!r} (mcp-biblioteket är {package_version('mcp')!r}), "
        f"pyproject.toml säger {context['version']!r}"
    )


@then("protonmail_mcp.__version__ should be the version in pyproject.toml")
def package_dunder_version(context):
    import protonmail_mcp

    assert protonmail_mcp.__version__ == context["version"]


@then("the latest version section in CHANGELOG.md should be the version in pyproject.toml")
def latest_section(context):
    released = [v for v, _ in rel.changelog_sections(context["changelog"]) if v != "Unreleased"]
    assert released, "CHANGELOG.md har inga versionsavsnitt"
    assert released[0] == context["version"]


@then("every version section should have a date and a link")
def dated_and_linked(context):
    links = rel.changelog_links(context["changelog"])
    for version, date in rel.changelog_sections(context["changelog"]):
        if version == "Unreleased":
            continue
        assert date, f"## [{version}] saknar datum"
        assert version in links, f"[{version}] saknar länkdefinition längst ned"


@then("the version sections should be listed newest first")
def newest_first(context):
    released = [v for v, _ in rel.changelog_sections(context["changelog"]) if v != "Unreleased"]
    assert released == sorted(released, key=rel.version_key, reverse=True)


@then("README.md should link to CHANGELOG.md")
def readme_links_changelog(context):
    assert "](CHANGELOG.md)" in context["readme"]


def _install_command(version: str) -> str:
    return f'uv tool install --python 3.12 "git+https://github.com/mattias242/protonmail-mcp-server@v{version}"'


@then("README.md should have an install command that installs the tag for the version in pyproject.toml")
def readme_installs_current_tag(context):
    assert _install_command(context["version"]) in context["readme"], (
        f"README.md saknar {_install_command(context['version'])}"
    )


@then("README.md should show how an existing installation is upgraded to that version")
def readme_shows_upgrade(context):
    upgrade = _install_command(context["version"]).replace("uv tool install", "uv tool install --force")
    assert upgrade in context["readme"], f"README.md saknar {upgrade}"


@then("the release notes for the version should exist and have the same install command")
def release_notes_install(context):
    notes = rel.ROOT / "release-notes" / f"v{context['version']}.md"
    assert notes.exists(), f"{notes.name} saknas"
    assert _install_command(context["version"]) in notes.read_text(encoding="utf-8")
