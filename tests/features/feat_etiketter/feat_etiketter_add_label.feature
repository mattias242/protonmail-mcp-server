Feature: Add a label to an email
  As an MCP client
  I want to be able to put a label on an email
  without the email being moved out of the mailbox it is in.

  Scenario: The label is added with UID COPY and the email stays in the Inbox
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Kvitton" to UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID COPY" with "42 "Labels/Kvitton""
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And the email with Message-ID "<a@x>" should be in "Labels/Kvitton"
    And Bridge should not have received "UID MOVE"

  Scenario: The label name may be given with the prefix Labels/
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Labels/Kvitton" to UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID COPY" with "42 "Labels/Kvitton""

  Scenario: A label that does not exist gives an error that points to create_folder
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Saknas" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "create_folder("Labels/Saknas")"
    And Bridge should not have received any write command

  Scenario: A UID that does not exist in the mailbox gives an error instead of "succeeded"
    Given the label "Labels/Kvitton" exists
    When I add the label "Kvitton" to UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Starred is not a label but starring
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Starred" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any write command

  Scenario: A folder is not a label
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Folders/Projekt" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "move_email"
    And Bridge should not have received any write command

  Scenario: If Bridge refuses, the client learns why
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And Bridge refuses COPY with "backend error"
    When I add the label "Kvitton" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "backend error"
