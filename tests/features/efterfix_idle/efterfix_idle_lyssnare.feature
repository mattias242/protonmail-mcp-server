Feature: A slow listener does not stop the watcher
  As a model subscribing to new email
  I want the watcher to carry on at once after every new email
  so that a session that has stopped reading does not delay the next email.

  The listeners (e.g. the resource notifications) run as tasks of their own; the watcher
  restarts IDLE without waiting for them, and stop() cleans them up too.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And watching INBOX has started with a listener that hangs

  Scenario: The next email shows up at once although the listener has not answered
    When an email with the subject "Först" arrives in INBOX and the listener has been called
    And an email with the subject "Sedan" arrives in INBOX
    Then the event queue for INBOX should contain the UIDs "4,5" within 1.0 seconds
    And the listener should have been called for both emails

  Scenario: stop cancels listeners that are still running
    When an email with the subject "Först" arrives in INBOX and the listener has been called
    And the watcher is stopped
    Then the listener call should have been cancelled
    And no watcher tasks or notification tasks should remain
