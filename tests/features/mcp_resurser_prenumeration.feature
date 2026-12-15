Feature: Prenumerera på ändringar i resurser
  Som MCP-klient
  vill jag kunna prenumerera på en mapp eller ett mejl
  så att jag får en notis när den ändras (t.ex. när nya mejl kommer)
  i stället för att behöva läsa om resursen hela tiden.

  Scenario: Servern annonserar att resurser går att prenumerera på
    When the client connects
    Then the server's capabilities should have resources.subscribe set

  Scenario: En prenumerant får en notis när mappen ändras
    Given the client subscribes to the mailbox resource for "Labels/Näs Samfällighet"
    When the server reports that the mailbox resource for "Labels/Näs Samfällighet" has changed
    Then the client should get a notification that "mailbox://Labels%2FN%C3%A4s%20Samf%C3%A4llighet" has changed

  Scenario: Ingen notis om en resurs man inte prenumererar på
    Given the client subscribes to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "Archive" has changed
    Then the client should not get any notification

  Scenario: Ingen notis efter avslutad prenumeration
    Given the client subscribes to the mailbox resource for "INBOX"
    And the client ends the subscription to the mailbox resource for "INBOX"
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the client should not get any notification

  Scenario: Notisen använder URI:n som klienten prenumererade med
    Given the client subscribes to the resource "mailbox://Folders/A/B"
    When the server reports that the mailbox resource for "Folders/A/B" has changed
    Then the client should get a notification that "mailbox://Folders/A/B" has changed

  Scenario: En stängd session städas bort
    Given a client that subscribes to the mailbox resource for "INBOX" has disconnected
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the message should not fail
    And no subscription should remain on the mailbox resource for "INBOX"

  Scenario: Ett fel i en session stoppar inte de andra
    Given two sessions subscribe to the mailbox resource for "INBOX"
    And the notification to the first session fails
    When the server reports that the mailbox resource for "INBOX" has changed
    Then the second session should still get the notification

  Scenario: Prenumeration på en okänd resurs vägras
    When the client tries to subscribe to the resource "file:///etc/passwd"
    Then the subscription should fail with the text "Okänd resurs"
