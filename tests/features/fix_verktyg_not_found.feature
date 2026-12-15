Feature: A clear error when an email does not exist
  As an MCP client
  I want an error message that says the email does not exist
  instead of an empty response that looks as if nothing happened.

  Scenario: Fetch an email with a UID that does not exist
    Given the mailbox "Archive" has no email with UID "999"
    When I call get_email with uid "999" in the mailbox "Archive"
    Then the call should fail with the message "Inget meddelande med UID 999 i Archive"

  Scenario: Fetch headers for a UID that does not exist
    Given the mailbox "INBOX" has no email with UID "999"
    When I call get_email_headers with uid "999" in the mailbox "INBOX"
    Then the call should fail with the message "Inget meddelande med UID 999 i INBOX"
