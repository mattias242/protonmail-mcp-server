Feature: Starred is not a target for move_email
  As a user of move_email
  I do not want to lose an email from the Inbox when I try to star it,
  since Bridge counts Starred as a system folder and removes the email from the source mailbox.

  Scenario: A move to Starred is rejected with a pointer to \Flagged
    Given the email with UID "3" is in "INBOX"
    When I move the email with UID "3" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "\Flagged"
    And Bridge should not have received any command

  Scenario: Case does not matter
    Given the email with UID "3" is in "Archive"
    When I move the email with UID "3" from "Archive" to "starred"
    Then the tool should give an error that mentions "Starred"
    And Bridge should not have received any command

  Scenario: A move from Starred to a folder works as before
    Given the email with UID "3" is in "Starred"
    When I move the email with UID "3" from "Starred" to "Archive"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "3 "Archive""
