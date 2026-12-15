Feature: Alla verktyg finns oavsett hur servern startas
  Som användare som startar MCP-servern
  vill jag att samma verktyg registreras vare sig servern startas med
  kommandot protonmail-mcp eller med python -m protonmail_mcp.server
  eftersom en server utan verktyg ser ut att fungera men inte kan göra något.

  Scenario: Servern startad som modul har alla verktyg
    When the server is started with "python -m protonmail_mcp.server"
    Then the started server should have the same tools as the command protonmail-mcp
    And the started server should have 29 tools

  Scenario: Servern startad med kommandot har alla verktyg
    When the server is started with the command protonmail-mcp
    Then the started server should have 29 tools
