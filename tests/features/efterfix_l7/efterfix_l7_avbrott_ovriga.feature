Feature: Avbrott når fram även i utkasten och bevakningen
  Som MCP-server
  vill jag att ett avbrutet anrop slutar direkt även när avbrottet kommer i samma ögonblick
  som det anropet väntar på blir klart, så att inget fortsätter i bakgrunden.

  Scenario: Väntan på nya mejl avbryts när bevakningen vaknar samtidigt
    Given a watcher of "INBOX" that has no new emails
    And a client is waiting for new emails in "INBOX"
    When the watcher wakes up without new emails at the same moment as the client cancels
    Then the wait should end as cancelled within a few seconds

  Scenario: Sparandet av ett utkast avbryts när Bridge svarar på APPEND
    Given an IMAP client where Bridge never answers searches
    When the client cancels at the same moment as Bridge answers the APPEND of a draft
    Then the save should end as cancelled within a few seconds
