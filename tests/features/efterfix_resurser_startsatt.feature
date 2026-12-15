Feature: The server can be started with python -m protonmail_mcp
  As a user who starts the MCP server
  I want to be able to start it with python -m protonmail_mcp (the package name)
  since that is the usual way to run a Python package as a program,
  and a server that does not start at all is worse than one that lacks a feature.

  Scenario: The server started as a package has the same tools, resources and prompts
    When the server is started with "python -m protonmail_mcp"
    Then the started server should have the same tools as with the command protonmail-mcp
    And the started server should have the resource "mailboxes://" and subscriptions to resources
    And the started server should have the prompts "sammanfatta_olasta, triagera_inkorgen, svara_pa_mejl, rensa_nyhetsbrev"
