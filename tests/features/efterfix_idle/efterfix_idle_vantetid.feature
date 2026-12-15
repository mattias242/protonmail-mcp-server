Feature: Bevakningen väntar allt längre när Bridge inte låter den köra IDLE
  Som användare som har Bridge igång hela dagen
  vill jag att bevakningen backar undan när IDLE inte fungerar
  så att den inte loggar in mot Bridge varje sekund i all evighet.

  Väntetiden börjar om först när en IDLE-omgång har gått klart, inte redan
  när inloggningen och SELECT lyckats.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: Väntetiden växer när Bridge nekar IDLE
    Given Bridge refuses IDLE
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds
    And the watcher should never have said that INBOX is watched
    And the error should only have been logged as a warning once

  Scenario: Väntetiden växer när Bridge bryter IDLE direkt
    Given Bridge closes the connection right after IDLE has started
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds

  Scenario: Väntetiden börjar om när en IDLE-omgång har gått klart
    Given Bridge refuses IDLE the first two times
    When watching INBOX is started with the wait 1 second, the cap 4 seconds and renewal every 0.1 second
    And an IDLE round has finished
    And Bridge is restarted
    Then the waits between the attempts should start with 1, 2, 1 seconds
