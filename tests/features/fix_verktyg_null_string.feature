Feature: Strängen "null" är ett sökord, inte ett utelämnat filter
  Som en MCP-klient
  vill jag att search_emails söker på exakt den text jag skickar
  så att ett ämne som "null" inte tyst blir en sökning utan ämnesfilter.

  Scenario: Sökning på ämnet "null" skickar ordet vidare som filter
    Given I am connected to the mailbox
    When I search in INBOX with subject "null"
    Then the IMAP search should get subject "null"

  Scenario: Ett uttryckligt null betyder fortfarande inget filter
    Given I am connected to the mailbox
    When I search in INBOX with from_addr set to JSON null
    Then the IMAP search should get from_addr None
