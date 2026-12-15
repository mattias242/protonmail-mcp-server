Feature: Mailbox names that contain "* " are listed with the right name
  As an MCP client
  I want a mailbox called "Folders/* Viktigt" to be listed with exactly that name,
  so that the name I get from list_mailboxes can be used in the next call.

  Scenario: A mailbox with "* " in the name is listed unchanged
    Given a real connection to a Bridge with the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b"
    When I list the mailboxes over the connection
    Then the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b" should be listed
    And no mailbox should be called "Folders/Viktigt"

  Scenario: The listed name can be used directly
    Given a real connection to a Bridge with the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b"
    When I list the emails in every listed mailbox over the connection
    Then every mailbox should be openable
