Feature: All tools are there however the server is started
  As a user who starts the MCP server
  I want the same tools to be registered whether the server is started with
  the command protonmail-mcp or with python -m protonmail_mcp.server
  since a server without tools looks as if it works but cannot do anything.

  Scenario: The server started as a module has all tools
    When the server is started with "python -m protonmail_mcp.server"
    Then the started server should have the same tools as the command protonmail-mcp
    And the started server should have 29 tools

  Scenario: The server started with the command has all tools
    When the server is started with the command protonmail-mcp
    Then the started server should have 29 tools
