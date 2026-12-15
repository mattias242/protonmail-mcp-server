Feature: The watcher waits longer and longer when Bridge does not let it run IDLE
  As a user who has Bridge running all day
  I want the watcher to back off when IDLE does not work
  so that it does not log in to Bridge every second forever.

  The wait starts over only when an IDLE round has completed, not already
  when the login and SELECT have succeeded.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: The wait grows when Bridge refuses IDLE
    Given Bridge refuses IDLE
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds
    And the watcher should never have said that INBOX is watched
    And the error should only have been logged as a warning once

  Scenario: The wait grows when Bridge breaks off IDLE at once
    Given Bridge closes the connection right after IDLE has started
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds

  Scenario: The wait starts over when an IDLE round has completed
    Given Bridge refuses IDLE the first two times
    When watching INBOX is started with the wait 1 second, the cap 4 seconds and renewal every 0.1 second
    And an IDLE round has finished
    And Bridge is restarted
    Then the waits between the attempts should start with 1, 2, 1 seconds
