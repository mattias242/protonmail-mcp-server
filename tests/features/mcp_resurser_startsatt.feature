Feature: Resurser, promptar och prenumerationer finns oavsett hur servern startas
  Som användare som startar MCP-servern
  vill jag att resurserna, promptarna och prenumerationerna finns vare sig servern
  startas med kommandot protonmail-mcp eller med python -m protonmail_mcp.server.

  Scenario Outline: Servern har resurser, promptar och prenumerationer
    When the server is started with <startsätt>
    Then the started server should have the resource "mailboxes://"
    And the started server should have the resource templates "mailbox://{mailbox}" and "email://{mailbox}/{uid}"
    And the started server should have the prompts "sammanfatta_olasta, triagera_inkorgen, svara_pa_mejl, rensa_nyhetsbrev"
    And the started server should advertise subscriptions to resources

    Examples:
      | startsätt                         |
      | "python -m protonmail_mcp.server" |
      | kommandot protonmail-mcp          |
