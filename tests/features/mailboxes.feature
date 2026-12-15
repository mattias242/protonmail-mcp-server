Feature: List mailboxes
  As an MCP client
  I want to list all folders in the mailbox
  to see which folders are available.

  Scenario: List all mailboxes
    Given I am connected to the IMAP server
    When I call list_mailboxes
    Then the result should be a list of mailboxes
    And every mailbox should have a name
