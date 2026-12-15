Feature: The watcher says so when Bridge has renumbered a mailbox
  As a model keeping an eye on new email
  I want to know when Bridge has changed UIDVALIDITY while the watcher was down
  and still see the emails that arrived during the outage
  so that no new email disappears silently.

  After a new UIDVALIDITY no old UIDs apply. The watcher therefore looks up
  the emails that arrived since it was last in step with Bridge by
  arrival time (INTERNALDATE), and skips those it has already reported
  (same Message-ID).

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And the server watches INBOX and tries again after 0.05 seconds
    And check_new_emails has been called for INBOX

  Scenario: check_new_emails shows the emails that arrived during the outage and says that UIDVALIDITY changed
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1,Under 2" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Under 2,Under 1"
    And the note should mention "UIDVALIDITY"
    And the note should mention "list_emails"

  Scenario: The note about UIDVALIDITY comes only once
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    And I call check_new_emails for INBOX
    Then the response should contain no emails
    And the response should have no note

  Scenario: An email already shown before the outage is not shown again
    Given an email with the subject "Före" has arrived and been shown by check_new_emails
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Under 1"

  Scenario: An email that arrives after the reconnection is shown together with those from the outage
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And an email with the subject "Efter" arrives in INBOX and the watcher has seen it
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Efter,Under 1"
    When an email with the subject "Sedan" arrives in INBOX and the watcher has seen it
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Sedan"

  Scenario: wait_for_new_email also says that UIDVALIDITY changed
    When Bridge is down for a while and renumbers INBOX
    And the watcher has reconnected
    And I wait for new emails in INBOX for at most 1 seconds
    Then the response should contain no emails
    And the note should mention "UIDVALIDITY"
