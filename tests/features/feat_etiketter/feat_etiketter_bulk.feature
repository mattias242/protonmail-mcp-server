Feature: Handle several emails in one call
  As an MCP client
  I want to be able to flag, move, delete and label up to 100 emails in one call
  and learn for every email whether it succeeded.

  Scenario: Several emails are marked as read with a single command
    Given the emails with UID "1, 5, 9" are in "INBOX"
    When I mark the UID list "1, 5, 9" in "INBOX" as read
    Then the result should have ok "1, 5, 9" and no failures
    And Bridge should have received "UID STORE" with "1,5,9 +FLAGS (\Seen)"

  Scenario: A missing UID is reported without stopping the others
    Given the emails with UID "1, 5" are in "INBOX"
    When I mark the UID list "1, 5, 9" in "INBOX" as read
    Then the result should have ok "1, 5" and UID "9" failed with "Inget meddelande med UID 9 i INBOX"
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Seen)"

  Scenario: Several emails are moved with UID MOVE in one command
    Given the emails with UID "1, 5" are in "INBOX"
    When I move the UID list "1, 5" from "INBOX" to "Archive"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID MOVE" with "1,5 "Archive""
    And Bridge should not have received "EXPUNGE"

  Scenario: The safety guards apply to lists too
    Given the emails with UID "1, 5" are in "Starred"
    When I move the UID list "1, 5" from "Starred" to "Trash"
    Then the tool should give an error that mentions "redan ligga i Trash"
    And Bridge should not have received any write command

  Scenario: Several emails are deleted to the Trash
    Given the emails with UID "1, 5" are in "INBOX"
    When I delete the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID MOVE" with "1,5 "Trash""

  Scenario: Permanent deletion of several emails touches only the given UIDs
    Given the emails with UID "1, 5, 6" are in "Trash"
    When I delete the UID list "1, 5" in "Trash" permanently
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "1,5"
    And Bridge should not have received "EXPUNGE"

  Scenario: Several emails get a label in one command
    Given the label "Labels/Kvitton" exists
    And the emails with UID "1, 5" are in "INBOX"
    When I add the label "Kvitton" to the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID COPY" with "1,5 "Labels/Kvitton""

  Scenario: The label is removed from several emails and the one lacking the label is reported
    Given the label "Labels/Kvitton" exists
    And the email with UID "1" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "11"
    And the email with UID "5" and Message-ID "<b@x>" is in "INBOX"
    When I remove the label "Kvitton" from the UID list "1, 5" in "INBOX"
    Then the result should have ok "1" and UID "5" failed with "har inte etiketten Labels/Kvitton"
    And Bridge should have received "UID EXPUNGE" with "11"

  Scenario: Several emails are starred
    Given the emails with UID "1, 5" are in "INBOX"
    When I star the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Flagged)"

  Scenario: More than 100 UIDs are rejected before Bridge is contacted
    When I mark 101 UIDs in "INBOX" as read
    Then the tool should give an error that mentions "högst 100"
    And Bridge should not have received any command

  Scenario: An invalid UID in the list rejects the whole call before Bridge is contacted
    When I mark the UID list "1, 5:9" in "INBOX" as read
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command
