Feature: Fetch a message by UID
  As an MCP client
  I want to fetch a complete message by its UID
  to read the content of a specific email.

  Scenario: Fetch a message with a valid UID
    Given I am connected to the IMAP server
    And a message with UID "456" exists in INBOX
    When I call get_email with uid "456"
    Then the result should contain the subject line "Test subject"
    And the result should contain the sender "sender@example.com"
    And the result should contain the body "Hello world!"
