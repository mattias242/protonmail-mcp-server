Feature: INBOX är samma resurs oavsett skiftläge
  Som MCP-klient som prenumererar på inkorgen
  vill jag få notiser oavsett om jag skriver INBOX, Inbox eller inbox
  eftersom IMAP (RFC 3501) och Bridge inte skiljer på skiftläge i namnet INBOX,
  och resursen går att läsa med alla stavningarna.

  Scenario Outline: En prenumeration på inkorgen med annat skiftläge får notisen
    Given the client subscribes to the resource "<uri>"
    When the watcher reports new emails in "INBOX"
    Then the client should get a notification that "<uri>" has changed

    Examples:
      | uri             |
      | mailbox://inbox |
      | mailbox://Inbox |
      | mailbox://INBOX |

  Scenario: Ett mejl i inkorgen är samma resurs oavsett skiftläge
    Given the client subscribes to the resource "email://inbox/42"
    When the server reports that the resource "email://INBOX/42" has changed
    Then the client should get a notification that "email://inbox/42" has changed

  Scenario: Andra mappnamn jämförs fortfarande exakt
    Given the client subscribes to the resource "mailbox://archive"
    When the server reports that the resource "mailbox://Archive" has changed
    Then the client should not get any notification
