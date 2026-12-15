Feature: Nya mejl ger resursnotiser
  Som MCP-klient som prenumererar på en mapp
  vill jag få notifications/resources/updated när ett nytt mejl kommer
  så att jag kan läsa om mappen direkt i stället för att fråga om och om igen.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And a client that is connected to the server and subscribes to "mailbox://INBOX"

  Scenario: Ett nytt mejl i en prenumererad mapp ger en notis
    When an email arrives in INBOX
    Then the client should get the notification resources/updated for "mailbox://INBOX"

  Scenario: Ett mejl i en mapp utan prenumeration ger ingen notis
    Given the server also watches "Folders/Kunder"
    When an email arrives in "Folders/Kunder"
    Then the client should not get any notification
