Feature: Move an email without touching other emails
  As an MCP client
  I want to be able to move a single email between mailboxes
  without other emails in the mailbox being affected or anything being deleted by mistake.

  Scenario: A move to a folder is done with UID MOVE and only on that email
    Given the email with UID "42" is in "INBOX"
    When I move the email with UID "42" from "INBOX" to "Archive"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Archive""
    And Bridge should not have received "EXPUNGE"
    And Bridge should not have received "UID STORE"

  # That the email then stays in the Inbox follows from Bridge's source code (see "Bridge facts" in CLAUDE.md);
  # the fake Bridge does not model it, so the scenario only checks the command.
  Scenario: A move to a label is done with UID MOVE and without EXPUNGE
    Given the email with UID "42" is in "INBOX"
    When I move the email with UID "42" from "INBOX" to "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Labels/Kvitton""
    And Bridge should not have received "EXPUNGE"

  Scenario: A move to the same mailbox is rejected since Bridge then deletes the email in Trash
    Given the email with UID "7" is in "Trash"
    When I move the email with UID "7" from "Trash" to "Trash"
    Then the tool should give an error that mentions "samma mapp"
    And Bridge should not have received any write command

  Scenario: A move to the Trash from a label is rejected
    Given the email with UID "7" is in "Starred"
    When I move the email with UID "7" from "Starred" to "Trash"
    Then the tool should give an error that mentions "redan ligga i Trash"
    And Bridge should not have received any write command

  Scenario: A move from All Mail is rejected with an understandable explanation
    Given the email with UID "7" is in "All Mail"
    When I move the email with UID "7" from "All Mail" to "Archive"
    Then the tool should give an error that mentions "All Mail"
    And Bridge should not have received any write command

  Scenario: A UID that does not exist in the source mailbox gives an error instead of "succeeded"
    When I move the email with UID "99999" from "INBOX" to "Archive"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: If Bridge refuses the move the client learns why
    Given the email with UID "42" is in "INBOX"
    And Bridge refuses MOVE with "operation not allowed"
    When I move the email with UID "42" from "INBOX" to "Archive"
    Then the tool should give an error that mentions "operation not allowed"
