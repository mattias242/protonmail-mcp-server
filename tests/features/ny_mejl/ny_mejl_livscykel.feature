Feature: The watcher follows the server's life cycle
  As a user of the MCP server
  I want the server to start at once even when Bridge is not running
  and the watcher to shut down cleanly when the server exits.

  Scenario: The server starts at once even when Bridge is down
    Given Bridge cannot be reached
    When the server starts
    Then the start-up should have taken under half a second
    And the session should have a watcher of INBOX that is not connected

  Scenario: The watcher starts with the server and stops when the server closes
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    When the server starts
    Then the watcher of INBOX should connect
    When the server is closed
    Then no watcher tasks should remain
    And Bridge should have no open connections

  Scenario: A switched-off watcher does not connect
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And PROTONMAIL_WATCH_ENABLED is false
    When the server starts
    Then the session should have a watcher that is switched off
    And Bridge should not have received any connection
