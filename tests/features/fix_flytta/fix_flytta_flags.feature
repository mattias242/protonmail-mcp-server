Feature: Mark emails as read or unread
  As an MCP client
  I want to know whether the marking was actually done
  instead of a "succeeded" for an email that does not exist.

  Scenario: Mark an existing email as read
    Given the email with UID "42" is in "INBOX"
    When I mark the email with UID "42" in "INBOX" as read
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 +FLAGS (\Seen)"

  Scenario: A UID that does not exist gives an error instead of "succeeded"
    When I mark the email with UID "99999" in "INBOX" as read
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: If Bridge refuses the marking the client learns why
    Given the email with UID "42" is in "INBOX"
    And Bridge refuses STORE with "backend error"
    When I mark the email with UID "42" in "INBOX" as unread
    Then the tool should give an error that mentions "backend error"
