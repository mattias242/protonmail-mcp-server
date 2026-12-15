Feature: Bevakningen säger till när Bridge har numrerat om en mapp
  Som modell som håller koll på nya mejl
  vill jag få veta när Bridge har bytt UIDVALIDITY medan bevakningen var nere
  och ändå få se de mejl som kom under avbrottet
  så att inget nytt mejl försvinner tyst.

  Efter ett nytt UIDVALIDITY gäller inga gamla UID:n. Bevakningen letar
  därför fram mejl som kommit sedan den senast var i fas med Bridge efter
  ankomsttid (INTERNALDATE), och hoppar över dem den redan har rapporterat
  (samma Message-ID).

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And the server watches INBOX and tries again after 0.05 seconds
    And check_new_emails has been called for INBOX

  Scenario: check_new_emails visar mejlen som kom under avbrottet och säger att UIDVALIDITY ändrats
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1,Under 2" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Under 2,Under 1"
    And the note should mention "UIDVALIDITY"
    And the note should mention "list_emails"

  Scenario: Anteckningen om UIDVALIDITY kommer bara en gång
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    And I call check_new_emails for INBOX
    Then the response should contain no emails
    And the response should have no note

  Scenario: Ett mejl som redan visats före avbrottet visas inte igen
    Given an email with the subject "Före" has arrived and been shown by check_new_emails
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Under 1"

  Scenario: Ett mejl som kommer efter återanslutningen visas tillsammans med dem från avbrottet
    When Bridge is down for a while, renumbers INBOX and emails with the subjects "Under 1" arrive meanwhile
    And the watcher has reconnected
    And an email with the subject "Efter" arrives in INBOX and the watcher has seen it
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Efter,Under 1"
    When an email with the subject "Sedan" arrives in INBOX and the watcher has seen it
    And I call check_new_emails for INBOX
    Then the response should contain the emails with the subjects "Sedan"

  Scenario: wait_for_new_email säger också att UIDVALIDITY ändrats
    When Bridge is down for a while and renumbers INBOX
    And the watcher has reconnected
    And I wait for new emails in INBOX for at most 1 seconds
    Then the response should contain no emails
    And the note should mention "UIDVALIDITY"
