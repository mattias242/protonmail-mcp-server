Feature: Ett avbrutet verktygsanrop släpper IMAP-anslutningen direkt
  Som MCP-server som tar emot flera verktygsanrop
  vill jag att ett anrop som klienten avbryter slutar direkt och släpper låset,
  även när avbrottet kommer i samma ögonblick som Bridge svarar,
  så att nästa verktygsanrop inte behöver vänta på en tidsgräns på 30 s.

  Scenario: Avbrottet kommer precis när Bridge svarar på NOOP
    Given an IMAP client where Bridge never answers UID commands
    And the client cancels the call at the same moment as Bridge answers NOOP
    When I mark the email with UID "1" in "INBOX" as read
    Then the call should end as cancelled within a few seconds
    And the next call should be able to take the lock at once
    And the flag change should never have been sent to Bridge
