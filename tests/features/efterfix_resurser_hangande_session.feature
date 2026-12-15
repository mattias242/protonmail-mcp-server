Feature: En session som slutat läsa glöms efter några tidsgränser i rad
  Som drift av MCP-servern
  vill jag att en klientsession som inte längre tar emot notiser till slut glöms
  i stället för att varje ny notis väntar ut hela tidsgränsen för den, för alltid,
  medan andra sessioner fortsätter få sina notiser.

  Scenario: En hängande session glöms efter tre tidsgränser i rad
    Given a session that has stopped reading and a session that reads subscribe to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "INBOX" has changed until the hanging session has hit three time limits in a row
    Then the hanging session's subscriptions should be removed
    And it should be logged that the session was forgotten
    And the session that reads should still subscribe and have got every notification

  Scenario: En enstaka tidsgräns glömmer inte sessionen
    Given a session subscribes to the mailbox resource for "INBOX"
    And the notification to it takes too long twice, then succeeds, and then takes too long twice more
    When the server reports that the mailbox resource for "INBOX" has changed five times
    Then the session should still subscribe to the mailbox resource for "INBOX"
