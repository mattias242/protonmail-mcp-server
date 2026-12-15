Feature: Söka olästa mail
  Som en MCP-klient
  vill jag kunna söka efter olästa mail
  för att snabbt hitta meddelanden jag inte har läst.

  Scenario: Söka olästa mail i INBOX
    Given I am connected to the IMAP server
    And INBOX contains unread messages with UID "101" and "102"
    When I call search_emails with unseen=true
    Then the result should be a list of UIDs
    And the list should contain "101" and "102"
