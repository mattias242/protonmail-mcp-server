Feature: Svar och vidarebefordran på ett mejl som inte finns ger ett handlingsbart fel
  Som modell som svarar på mejl
  vill jag få veta att UID:t inte finns i mappen
  i stället för ett tyst false, så att jag rättar mailbox i stället för att gissa.

  Scenario Outline: Ett UID från fel mapp
    Given the mailbox "INBOX" has no message with UID "99"
    When I call <verktyg> with uid "99" in the mailbox "INBOX"
    Then the call should fail with the text "Inget meddelande med UID 99 i INBOX"
    And the error should say that UIDs are per mailbox
    And no email should have been sent

    Examples:
      | verktyg        |
      | reply_to_email |
      | forward_email  |
