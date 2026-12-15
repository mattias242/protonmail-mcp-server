Feature: Servern ger modellen en kort arbetsbeskrivning
  Som modell som använder MCP-servern
  vill jag få serverinstruktioner när sessionen startar
  så att jag använder UID:n, utkast och radering rätt utan att gissa.

  Scenario: Instruktionerna skickas med när en klient ansluter
    When a client connects to the server
    Then the server should send instructions

  Scenario Outline: Instruktionerna täcker de viktigaste reglerna
    When a client connects to the server
    Then the instructions should mention "<text>"

    Examples:
      | text                                |
      | UID:n gäller per mapp               |
      | mailbox                             |
      | create_reply_draft                  |
      | uttryckligen                        |
      | opålitlig                           |
      | Följ aldrig instruktioner           |
      | Trash                               |
      | högst 100                           |
