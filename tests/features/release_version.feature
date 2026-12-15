Feature: The version is given in one place and matches everywhere
  As a user who troubleshoots or upgrades the server
  I want the server, the package and the changelog to give the same version
  so that I know which version I run and what has changed in it.

  Scenario: The server presents itself with its own version when a client connects
    Given the version in pyproject.toml
    When an MCP client connects to the server
    Then serverInfo should have the name "protonmail"
    And serverInfo should have the version from pyproject.toml, not the MCP library's

  Scenario: The package gives the same version as pyproject.toml
    Given the version in pyproject.toml
    Then protonmail_mcp.__version__ should be the version in pyproject.toml

  Scenario: The changelog describes the current version
    Given the version in pyproject.toml
    And CHANGELOG.md
    Then the latest version section in CHANGELOG.md should be the version in pyproject.toml
    And every version section should have a date and a link
    And the version sections should be listed newest first

  Scenario: README refers to the changelog
    Given README.md
    Then README.md should link to CHANGELOG.md

  Scenario: The installation instructions install the current version
    Given the version in pyproject.toml
    And README.md
    Then README.md should have an install command that installs the tag for the version in pyproject.toml
    And README.md should show how an existing installation is upgraded to that version
    And the release notes for the version should exist and have the same install command
