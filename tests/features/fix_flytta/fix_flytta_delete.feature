Feature: Delete an email to the Trash
  As an MCP client
  I want "delete" to move the email to the Trash as in Proton's own apps,
  and permanent deletion to happen only when I explicitly ask for it.

  Scenario: Delete moves the email to Trash
    Given the email with UID "42" is in "INBOX"
    When I delete the email with UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Trash""
    And Bridge should not have received "EXPUNGE"
    And Bridge should not have received "UID EXPUNGE"

  Scenario: Deleting an email that is already in Trash requires explicit permanent deletion
    Given the email with UID "7" is in "Trash"
    When I delete the email with UID "7" in "Trash"
    Then the tool should give an error that mentions "permanent=True"
    And Bridge should not have received any write command

  Scenario: Permanent deletion in Trash removes only that email
    Given the email with UID "7" is in "Trash"
    When I delete the email with UID "7" in "Trash" permanently
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "7 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "7"
    And Bridge should not have received "EXPUNGE"

  Scenario: Permanent deletion outside Trash and Drafts is rejected
    Given the email with UID "42" is in "INBOX"
    When I delete the email with UID "42" in "INBOX" permanently
    Then the tool should give an error that mentions "bara i Trash"
    And Bridge should not have received any write command

  Scenario: Deleting in All Mail is rejected with an understandable explanation
    Given the email with UID "7" is in "All Mail"
    When I delete the email with UID "7" in "All Mail"
    Then the tool should give an error that mentions "All Mail"
    And Bridge should not have received any write command

  Scenario: A UID that does not exist gives an error instead of "succeeded"
    When I delete the email with UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: If the permanent deletion is refused the deletion mark is removed again
    Given the email with UID "7" is in "Trash"
    And Bridge refuses EXPUNGE with "operation not allowed"
    When I delete the email with UID "7" in "Trash" permanently
    Then the tool should give an error that mentions "operation not allowed"
    And Bridge should have received "UID STORE" with "7 -FLAGS (\Deleted)"
