Feature: A session that disconnects is forgotten at once
  As the operator of the MCP server
  I want the subscriptions of a client that has disconnected to be removed when the session closes
  and not only when the next notification to it fails
  since a long-running server otherwise accumulates dead sessions.

  Scenario: The registry is empty before any notification has been sent
    Given a real client session subscribes to "mailbox://INBOX" and "email://INBOX/42"
    When the client disconnects
    Then no session should remain in the subscription registry
    And no notification should have been sent
