Feature: Remove a label from an email
  As an MCP client
  I want to be able to remove a label from an email
  without the email being moved, deleted or losing other labels.

  Scenario: The label is removed with UID EXPUNGE on the email's UID in the label
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "7 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "7"
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And the email with Message-ID "<a@x>" should not be in "Labels/Kvitton"
    And Bridge should not have received "EXPUNGE"

  Scenario: Other emails in the label are not affected, not even those with a similar Message-ID
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    And the email with UID "43" and Message-ID "<ba@x>" is in "INBOX"
    And the email with Message-ID "<ba@x>" has the label "Labels/Kvitton" with UID "8"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And the email with Message-ID "<ba@x>" should be in "Labels/Kvitton"
    And Bridge should not have received "UID EXPUNGE" with "8"

  Scenario: An email that does not have the label gives an error and nothing changes
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "har inte etiketten Labels/Kvitton"
    And Bridge should not have received any write command

  Scenario: The label can be removed directly in the label's own view
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    When I remove the label "Kvitton" from UID "7" in "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID EXPUNGE" with "7"
    And the email with Message-ID "<a@x>" should be in "INBOX"

  Scenario: A label that does not exist gives an error that points to create_folder
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the label "Saknas" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "create_folder("Labels/Saknas")"
    And Bridge should not have received any write command

  Scenario: A UID that does not exist in the mailbox gives an error
    Given the label "Labels/Kvitton" exists
    When I remove the label "Kvitton" from UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: If Bridge refuses the removal no deletion mark is left behind
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    And Bridge refuses EXPUNGE with "backend error"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "backend error"
    And Bridge should have received "UID STORE" with "7 -FLAGS (\Deleted)"
