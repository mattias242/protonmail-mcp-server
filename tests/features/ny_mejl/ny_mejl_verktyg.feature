Feature: Tools for new email
  As a model helping the user with the email
  I want to be able to ask for emails that have arrived since last time and wait for the next one
  so that I can react to new emails without listing the whole inbox over and over again.

  The tools read the watcher's event queue when the mailbox is watched. Otherwise they
  ask Bridge directly via the ordinary connection, and say so in the response.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: check_new_emails shows emails that have arrived since the previous call
    Given the server watches INBOX
    When an email with the subject "Offert" arrives in INBOX and the watcher has seen it
    And I call check_new_emails for INBOX
    Then the response should contain the UIDs "4" with mailbox "INBOX"
    And the response should say that INBOX is watched
    And the response should have the time of the latest event
    When I call check_new_emails for INBOX
    Then the response should contain no emails

  Scenario: check_new_emails since a given UID
    Given the server watches INBOX
    When I call check_new_emails for INBOX with since_uid "1"
    Then the response should contain the UIDs "3,2" with mailbox "INBOX"

  Scenario: Without a watcher Bridge is asked directly
    Given watching is switched off
    When I call check_new_emails for INBOX
    Then the response should contain no emails
    And the note should mention "Första anropet"
    When an email with the subject "Offert" arrives in INBOX
    And I call check_new_emails for INBOX
    Then the response should contain the UIDs "4" with mailbox "INBOX"
    And the response should say that INBOX is not watched
    And the note should mention "avstängd"

  Scenario: check_new_emails marks nothing as read
    Given watching is switched off
    When I call check_new_emails for INBOX with since_uid "0"
    Then the response should contain the UIDs "3,2,1" with mailbox "INBOX"
    And Bridge should only have received fetches with BODY.PEEK
    And no email in INBOX should be marked as read

  Scenario Outline: wait_for_new_email returns when an email arrives
    Given <watching>
    When I wait for new emails in INBOX for at most 5 seconds and an email with the subject "Svar" arrives after 0.3 seconds
    Then the response should contain the UIDs "4" with mailbox "INBOX"
    And the wait should not have timed out
    And the wait should have taken under 2 seconds

    Examples:
      | watching                  |
      | the server watches INBOX     |
      | watching is switched off   |

  Scenario: wait_for_new_email says so when the time has run out
    Given the server watches INBOX
    When I wait for new emails in INBOX for at most 1 seconds
    Then the response should contain no emails
    And the wait should have timed out

  Scenario Outline: Other tools can run while wait_for_new_email waits
    Given <watching>
    When I wait for new emails in INBOX for at most 3 seconds and list INBOX meanwhile
    Then the listing should have finished while the wait was going on

    Examples:
      | watching                  |
      | the server watches INBOX     |
      | watching is switched off   |

  Scenario: timeout_seconds outside 1–300 is rejected
    When I call wait_for_new_email with timeout_seconds 301
    Then the call should be rejected without Bridge being contacted
