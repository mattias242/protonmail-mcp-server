Feature: Delete a message
  As an MCP client
  I want to be able to delete a message by its UID
  to clean up my mailbox. What is deleted ends up in the Trash.

  Scenario: Delete a message with a valid UID
    Given I am connected to the IMAP server
    And message with UID "99" exists in INBOX
    When I call delete_email with uid "99"
    Then the deletion should have succeeded
    And the IMAP client should have called delete_message with UID "99" without permanent deletion
