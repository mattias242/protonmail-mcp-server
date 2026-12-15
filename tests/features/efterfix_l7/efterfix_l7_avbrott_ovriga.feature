Feature: Cancellations get through in the drafts and the watcher as well
  As an MCP server
  I want a cancelled call to end at once even when the cancellation arrives at the same moment
  as what the call is waiting for completes, so that nothing carries on in the background.

  Scenario: The wait for new email is cancelled when the watcher wakes up at the same time
    Given a watcher of "INBOX" that has no new emails
    And a client is waiting for new emails in "INBOX"
    When the watcher wakes up without new emails at the same moment as the client cancels
    Then the wait should end as cancelled within a few seconds

  Scenario: Saving a draft is cancelled when Bridge answers the APPEND
    Given an IMAP client where Bridge never answers searches
    When the client cancels at the same moment as Bridge answers the APPEND of a draft
    Then the save should end as cancelled within a few seconds
