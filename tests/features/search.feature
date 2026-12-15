Feature: Search unread email
  As an MCP client
  I want to be able to search for unread email
  to quickly find messages I have not read.

  Scenario: Search unread email in INBOX
    Given I am connected to the IMAP server
    And INBOX contains unread messages with UID "101" and "102"
    When I call search_emails with unseen=true
    Then the result should be a list of UIDs
    And the list should contain "101" and "102"
