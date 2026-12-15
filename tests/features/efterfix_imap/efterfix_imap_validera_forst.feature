Feature: Ogiltiga argument avvisas innan Bridge kontaktas
  Som användare av ett läsverktyg
  vill jag att ett ogiltigt mappnamn eller UID stoppas innan något skickas,
  så att inte ens en inloggning eller NOOP går ut med ett värde som inte håller.

  Scenario: Ett mappnamn med radbrytning i get_email avvisas utan att Bridge kontaktas
    When I fetch the email with UID "1" in "INBOX\r\nA1 DELETE INBOX"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command

  Scenario: Ett UID som inte är ett tal avvisas utan att Bridge kontaktas
    When I fetch the email with UID "1:*" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: Ett mappnamn med radbrytning i get_mailbox_status avvisas utan att Bridge kontaktas
    When I fetch the status of "INBOX\r\nA1 DELETE INBOX"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command
