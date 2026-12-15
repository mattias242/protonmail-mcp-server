Feature: Dokumentationen stämmer med koden
  Som användare som läser README.md, eller agent som läser CLAUDE.md,
  vill jag att verktyg, resurser, promptar, inställningar och moduler som
  dokumentationen nämner är exakt de som finns i koden
  så att jag inte letar efter ett verktyg som inte finns eller missar en spärr.

  Scenario: README listar exakt de verktyg som servern registrerar
    Given README.md and the registered server
    Then the tool tables in README.md should contain exactly the server's tools

  Scenario: README anger rätt effekt för varje verktyg
    Given README.md and the registered server
    Then the effect column for every tool should match the tool's annotations

  Scenario: README listar alla inställningar med rätt standardvärde
    Given README.md and the registered server
    Then the settings table in README.md should contain exactly the settings in config.py
    And every setting's default should match config.py

  Scenario: README listar resurserna och promptarna
    Given README.md and the registered server
    Then the resource table in README.md should contain exactly the server's resources and resource templates
    And the prompt table in README.md should contain exactly the server's prompts

  Scenario: CLAUDE.md:s modulkarta täcker alla moduler
    Given CLAUDE.md and the source code
    Then the module map in CLAUDE.md should contain exactly the modules in src/protonmail_mcp
