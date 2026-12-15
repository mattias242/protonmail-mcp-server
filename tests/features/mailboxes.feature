Feature: Lista brevlådor
  Som en MCP-klient
  vill jag lista alla mappar i brevlådan
  för att se vilka mappar som finns tillgängliga.

  Scenario: Lista alla brevlådor
    Given I am connected to the IMAP server
    When I call list_mailboxes
    Then the result should be a list of mailboxes
    And every mailbox should have a name
