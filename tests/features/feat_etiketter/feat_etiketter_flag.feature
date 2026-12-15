Feature: Star emails
  As an MCP client
  I want to be able to star and unstar emails
  so that they show under Starred in Proton.

  Scenario: Starring sets \Flagged on exactly that email
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I star UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 +FLAGS (\Flagged)"

  Scenario: Unflagging removes \Flagged and the email stays
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the star from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 -FLAGS (\Flagged)"
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And Bridge should not have received "UID EXPUNGE"

  Scenario: A UID that does not exist gives an error instead of "succeeded"
    When I star UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command
