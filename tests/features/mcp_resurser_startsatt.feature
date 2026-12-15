Feature: Resources, prompts and subscriptions are there however the server is started
  As a user who starts the MCP server
  I want the resources, the prompts and the subscriptions to be there whether the server
  is started with the command protonmail-mcp or with python -m protonmail_mcp.server.

  Scenario Outline: The server has resources, prompts and subscriptions
    When the server is started with <startsätt>
    Then the started server should have the resource "mailboxes://"
    And the started server should have the resource templates "mailbox://{mailbox}" and "email://{mailbox}/{uid}"
    And the started server should have the prompts "sammanfatta_olasta, triagera_inkorgen, svara_pa_mejl, rensa_nyhetsbrev"
    And the started server should advertise subscriptions to resources

    Examples:
      | startsätt                         |
      | "python -m protonmail_mcp.server" |
      | kommandot protonmail-mcp          |
