Feature: The high-water mark for new email cannot be poisoned
  As a user
  I want no call to be able to get the server to skip real new emails
  so that an email never disappears from "new email" because someone gave a strange UID.

  The high-water mark only moves forward, only to the highest UID actually
  shown, and never past the latest email in the mailbox. since_uid is a
  one-off question and does not change it.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario Outline: A made-up high since_uid must not hide the next email
    Given <watching>
    And I have called check_new_emails for INBOX
    When I call check_new_emails for INBOX with since_uid "999999999"
    Then the response should contain no emails
    When an email with the subject "Offert" arrives in INBOX
    And I wait for new emails in INBOX for at most 5 seconds
    Then the response should contain the UIDs "4" with mailbox "INBOX"

    Examples:
      | watching                |
      | the server watches INBOX   |
      | watching is switched off |

  Scenario: since_uid does not move the high-water mark backward or forward
    Given the server watches INBOX
    And I have called check_new_emails for INBOX
    When I call check_new_emails for INBOX with since_uid "1"
    Then the response should contain the UIDs "3,2" with mailbox "INBOX"
    When I call check_new_emails for INBOX
    Then the response should contain no emails

  Scenario: Another mailbox does not affect the INBOX high-water mark
    Given the server watches INBOX
    And I have called check_new_emails for INBOX
    When an email with the subject "Offert" arrives in INBOX
    And I call check_new_emails for "Folders/Kunder" with since_uid "999999999"
    And I wait for new emails in INBOX for at most 5 seconds
    Then the response should contain the UIDs "4" with mailbox "INBOX"

  Scenario: A wait_for_new_email that times out does not move the high-water mark
    Given watching is switched off
    And I have called check_new_emails for INBOX
    When I wait for new emails in INBOX for at most 1 seconds
    Then the high-water mark for INBOX should be UID 3
