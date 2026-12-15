Feature: UIDs and mailbox names with hidden characters are rejected
  As a user of a reading tool
  I want a UID or mailbox name with a trailing line break or
  digits from other scripts to be rejected,
  since the line break would otherwise be sent straight out in the IMAP command.

  Scenario: A UID with a trailing line break is rejected
    Given the email with UID "123" is in "INBOX"
    When I fetch the email with UID "123\n" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: A UID with digits from another script is rejected
    When I fetch the email with UID "１２３" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: A mailbox name with a trailing line break is rejected
    When I fetch the status of "INBOX\n"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command
