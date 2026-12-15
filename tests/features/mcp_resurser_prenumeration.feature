Feature: Subscribe to changes in resources
  As an MCP client
  I want to be able to subscribe to a mailbox or an email
  so that I get a notification when it changes (e.g. when new email arrives)
  instead of having to read the resource again all the time.

  Scenario: The server announces that resources can be subscribed to
    When the client connects
    Then the server's capabilities should have resources.subscribe set

  Scenario: A subscriber gets a notification when the mailbox changes
    Given the client subscribes to the mailbox resource for "Labels/Näs Samfällighet"
    When the server reports that the mailbox resource for "Labels/Näs Samfällighet" has changed
    Then the client should get a notification that "mailbox://Labels%2FN%C3%A4s%20Samf%C3%A4llighet" has changed

  Scenario: No notification about a resource one does not subscribe to
    Given the client subscribes to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "Archive" has changed
    Then the client should not get any notification

  Scenario: No notification after the subscription has ended
    Given the client subscribes to the mailbox resource for "INBOX"
    And the client ends the subscription to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the client should not get any notification

  Scenario: The notification uses the URI the client subscribed with
    Given the client subscribes to the resource "mailbox://Folders/A/B"
    When the server reports that the mailbox resource for "Folders/A/B" has changed
    Then the client should get a notification that "mailbox://Folders/A/B" has changed

  Scenario: A closed session is cleaned up
    Given a client that subscribes to the mailbox resource for "INBOX" has disconnected
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the message should not fail
    And no subscription should remain on the mailbox resource for "INBOX"

  Scenario: An error in one session does not stop the others
    Given two sessions subscribe to the mailbox resource for "INBOX"
    And the notification to the first session fails
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the second session should still get the notification

  Scenario: A subscription to an unknown resource is refused
    When the client tries to subscribe to the resource "file:///etc/passwd"
    Then the subscription should fail with the text "Okänd resurs"
