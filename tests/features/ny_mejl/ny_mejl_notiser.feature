Feature: New email gives resource notifications
  As an MCP client subscribing to a mailbox
  I want notifications/resources/updated when a new email arrives
  so that I can read the mailbox again at once instead of asking over and over again.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And a client that is connected to the server and subscribes to "mailbox://INBOX"

  Scenario: A new email in a subscribed mailbox gives a notification
    When an email arrives in INBOX
    Then the client should get the notification resources/updated for "mailbox://INBOX"

  Scenario: An email in a mailbox without a subscription gives no notification
    Given the server also watches "Folders/Kunder"
    When an email arrives in "Folders/Kunder"
    Then the client should not get any notification
