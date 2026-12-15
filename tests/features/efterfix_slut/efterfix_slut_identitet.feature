Feature: The same Proton email is recognised by Proton's own message id
  As an MCP client
  I want move_email, delete_email and remove_label to count an email as
  "the same email" only when it really is (X-Pm-Internal-Id), since two different emails
  can have the same Message-ID, time and size, and an ambiguous case to become an error
  instead of a claimed success.

  Scenario: Another email with the same Message-ID, time and size in the Trash does not prevent the deletion
    Given the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "9"
    When I delete the UID list "1" in "INBOX"
    Then the tool should answer that UID "1" succeeded
    And the email "<a@x>" should only be in "Trash, All Mail"
    And the email "tvillingen" should only be in "Trash"

  Scenario: The same Proton email already in the Trash is left untouched
    Given the email "<a@x>" is in "Sent" with UID "1" and in All Mail with UID "50"
    And the same Proton email "<a@x>" also shows in "Trash" with UID "9"
    When I delete the email with UID "1" in "Sent"
    Then the tool should answer that it succeeded
    And the response should have an explanation that mentions "ligger redan i papperskorgen"
    And Bridge should not have received any write commands

  Scenario: Without X-Pm-Internal-Id several identical emails in the target become an error, not a success
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvilling 1" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "9"
    And another email "tvilling 2" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "10"
    When I delete the UID list "1" in "INBOX"
    Then no UID should have succeeded
    And the tool should give an error that mentions "går inte att avgöra"
    And Bridge should not have received any write commands
    And the email "<a@x>" should only be in "INBOX, All Mail"

  Scenario: The label is removed from the right email when a twin has the same label
    Given the email "<a@x>" is in "INBOX" with UID "1"
    And the same Proton email "<a@x>" also shows in "Labels/Kvitton" with UID "3"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is in "INBOX" with UID "2"
    And the email "tvillingen" also shows in "Labels/Kvitton" with UID "4"
    When I remove the label "Kvitton" from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should only be in "INBOX"
    And the email "tvillingen" should only be in "INBOX, Labels/Kvitton"
