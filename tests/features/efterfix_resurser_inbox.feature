Feature: INBOX is the same resource whatever the case
  As an MCP client subscribing to the inbox
  I want notifications whether I write INBOX, Inbox or inbox
  since IMAP (RFC 3501) and Bridge do not distinguish case in the name INBOX,
  and the resource can be read with all the spellings.

  Scenario Outline: A subscription to the inbox with a different case gets the notification
    Given the client subscribes to the resource "<uri>"
    When the watcher reports new emails in "INBOX"
    Then the client should get a notification that "<uri>" has changed

    Examples:
      | uri             |
      | mailbox://inbox |
      | mailbox://Inbox |
      | mailbox://INBOX |

  Scenario: An email in the inbox is the same resource whatever the case
    Given the client subscribes to the resource "email://inbox/42"
    When the server reports that the resource "email://INBOX/42" has changed
    Then the client should get a notification that "email://inbox/42" has changed

  Scenario: Other mailbox names are still compared exactly
    Given the client subscribes to the resource "mailbox://archive"
    When the server reports that the resource "mailbox://Archive" has changed
    Then the client should not get any notification
