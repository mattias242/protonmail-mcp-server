Feature: A cancelled tool call releases the IMAP connection at once
  As an MCP server receiving several tool calls
  I want a call that the client cancels to end at once and release the lock,
  even when the cancellation arrives at the same moment as Bridge answers,
  so that the next tool call does not have to wait for a 30 s time limit.

  Scenario: The cancellation arrives just as Bridge answers the NOOP
    Given an IMAP client where Bridge never answers UID commands
    And the client cancels the call at the same moment as Bridge answers NOOP
    When I mark the email with UID "1" in "INBOX" as read
    Then the call should end as cancelled within a few seconds
    And the next call should be able to take the lock at once
    And the flag change should never have been sent to Bridge
