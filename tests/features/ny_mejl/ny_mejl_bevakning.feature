Feature: The server notices when new email arrives
  As a model helping the user with the email
  I want to know when a new email comes in without asking Bridge over and over again
  so that I can react at once, without anything being marked as read.

  The watcher runs IMAP IDLE in connections of its own, one per mailbox, never in the
  shared connection the tools use. Bridge disconnects an IDLE that has
  lasted 29 minutes, so it is renewed before that.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: A new email gives an event to the listeners
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    And the event queue for INBOX should contain UID 4

  Scenario: Emails that were there when the watcher started do not count as new
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should only have got UID 4

  Scenario: New emails are not marked as read
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    And Bridge should only have received fetches with BODY.PEEK
    And the email with UID 4 should still be unread

  Scenario: The watcher does not use the tools' shared connection
    Given watching INBOX has started
    Then the watcher should have its own connection to Bridge
    And the tools' shared connection should not have been used

  Scenario: IDLE is renewed before Bridge disconnects it
    Given watching INBOX has started with renewal every 0.2 second
    When 0.9 seconds have passed
    Then Bridge should have received at least 3 IDLE on the same connection
    And the watcher should still watch INBOX

  Scenario: The watcher reconnects when Bridge is restarted and misses no email
    Given watching INBOX has started
    When Bridge is restarted and an email with the subject "Under avbrottet" arrives meanwhile
    Then the watcher should have reconnected
    And the listener should have got the email with UID 4 in INBOX with the subject "Under avbrottet"

  Scenario: The wait between attempts doubles up to the cap
    Given a Bridge that cannot be reached
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds

  Scenario: A new UIDVALIDITY resets the high-water mark
    Given watching INBOX has started
    When Bridge changes UIDVALIDITY for INBOX and renumbers the emails to 1 and 2
    And Bridge is restarted
    Then the watcher should have reconnected
    When an email with the subject "Efter bytet" arrives in INBOX
    Then the listener should have got the email with UID 3 in INBOX with the subject "Efter bytet"

  Scenario: Start-up does not wait for a Bridge that is down
    Given a Bridge that cannot be reached
    When watching INBOX is started
    Then start should have returned at once
    And the watcher should not watch INBOX right now

  Scenario: A switched-off watcher does not connect at all
    When the watcher is started with PROTONMAIL_WATCH_ENABLED=false
    Then Bridge should not have received any connection

  Scenario: stop cleans up all background tasks and connections
    Given INBOX and "Folders/Kunder" are watched
    When the watcher is stopped
    Then no watcher tasks should remain
    And Bridge should have no open connections

  Scenario: A listener that crashes does not stop the watcher
    Given watching INBOX has started with a listener that raises an error
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    When an email with the subject "Nästa" arrives in INBOX
    Then the listener should have got the email with UID 5 in INBOX with the subject "Nästa"
