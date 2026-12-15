Feature: Versionen anges på ett ställe och stämmer överallt
  Som användare som felsöker eller uppgraderar servern
  vill jag att servern, paketet och ändringsloggen anger samma version
  så att jag vet vilken version jag kör och vad som ändrats i den.

  Scenario: Servern presenterar sig med sin egen version när en klient ansluter
    Given the version in pyproject.toml
    When an MCP client connects to the server
    Then serverInfo should have the name "protonmail"
    And serverInfo should have the version from pyproject.toml, not the MCP library's

  Scenario: Paketet anger samma version som pyproject.toml
    Given the version in pyproject.toml
    Then protonmail_mcp.__version__ should be the version in pyproject.toml

  Scenario: Ändringsloggen beskriver den aktuella versionen
    Given the version in pyproject.toml
    And CHANGELOG.md
    Then the latest version section in CHANGELOG.md should be the version in pyproject.toml
    And every version section should have a date and a link
    And the version sections should be listed newest first

  Scenario: README hänvisar till ändringsloggen
    Given README.md
    Then README.md should link to CHANGELOG.md

  Scenario: Installationsinstruktionerna installerar den aktuella versionen
    Given the version in pyproject.toml
    And README.md
    Then README.md should have an install command that installs the tag for the version in pyproject.toml
    And README.md should show how an existing installation is upgraded to that version
    And the release notes for the version should exist and have the same install command
