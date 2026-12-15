Feature: Invalid arguments are rejected before Bridge is contacted
  As a user of a reading tool
  I want an invalid mailbox name or UID to be stopped before anything is sent,
  so that not even a login or a NOOP goes out with a value that does not hold.

  Scenario: A mailbox name with a line break in get_email is rejected without contacting Bridge
    When I fetch the email with UID "1" in "INBOX\r\nA1 DELETE INBOX"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command

  Scenario: A UID that is not a number is rejected without contacting Bridge
    When I fetch the email with UID "1:*" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: A mailbox name with a line break in get_mailbox_status is rejected without contacting Bridge
    When I fetch the status of "INBOX\r\nA1 DELETE INBOX"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command
