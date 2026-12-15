Feature: Servern går att starta med python -m protonmail_mcp
  Som användare som startar MCP-servern
  vill jag kunna starta den med python -m protonmail_mcp (paketets namn)
  eftersom det är det vanliga sättet att köra ett Python-paket som program,
  och en server som inte startar alls är värre än en som saknar en funktion.

  Scenario: Servern startad som paket har samma verktyg, resurser och promptar
    When the server is started with "python -m protonmail_mcp"
    Then the started server should have the same tools as with the command protonmail-mcp
    And the started server should have the resource "mailboxes://" and subscriptions to resources
    And the started server should have the prompts "sammanfatta_olasta, triagera_inkorgen, svara_pa_mejl, rensa_nyhetsbrev"
