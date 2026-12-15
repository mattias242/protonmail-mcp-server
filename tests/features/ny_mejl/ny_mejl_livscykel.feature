Feature: Bevakningen följer serverns livscykel
  Som användare av MCP-servern
  vill jag att servern startar direkt även när Bridge inte körs
  och att bevakningen stängs ner rent när servern avslutas.

  Scenario: Servern startar direkt även när Bridge är nere
    Given Bridge cannot be reached
    When the server starts
    Then the start-up should have taken under half a second
    And the session should have a watcher of INBOX that is not connected

  Scenario: Bevakningen startar med servern och stoppas när servern stängs
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    When the server starts
    Then the watcher of INBOX should connect
    When the server is closed
    Then no watcher tasks should remain
    And Bridge should have no open connections

  Scenario: Avstängd bevakning ansluter inte
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And PROTONMAIL_WATCH_ENABLED is false
    When the server starts
    Then the session should have a watcher that is switched off
    And Bridge should not have received any connection
