Feature: A session that has stopped reading is forgotten after a few time limits in a row
  As the operator of the MCP server
  I want a client session that no longer receives notifications to be forgotten in the end
  instead of every new notification waiting out the whole time limit for it, forever,
  while other sessions keep getting their notifications.

  Scenario: A hanging session is forgotten after three time limits in a row
    Given a session that has stopped reading and a session that reads subscribe to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "INBOX" has changed until the hanging session has hit three time limits in a row
    Then the hanging session's subscriptions should be removed
    And it should be logged that the session was forgotten
    And the session that reads should still subscribe and have got every notification

  Scenario: A single time limit does not forget the session
    Given a session subscribes to the mailbox resource for "INBOX"
    And the notification to it takes too long twice, then succeeds, and then takes too long twice more
    When the server reports that the mailbox resource for "INBOX" has changed five times
    Then the session should still subscribe to the mailbox resource for "INBOX"
