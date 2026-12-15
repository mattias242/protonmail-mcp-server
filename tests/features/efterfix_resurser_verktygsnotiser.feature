Feature: Notiser när serverns egna verktyg ändrar brevlådan
  Som MCP-klient som prenumererar på en mapp, ett mejl eller mapplistan
  vill jag få en notis när serverns egna verktyg ändrar resursen
  (markerar, flyttar, raderar, etiketterar, skapar mappar, sparar utkast, skickar)
  så att jag inte visar inaktuell data efter något som gjordes i samma server.
  Ändringar som andra klienter gör (Proton-appen, webben) notifieras bara som
  nya mejl i de bevakade mapparna (PROTONMAIL_WATCH_MAILBOXES).

  Scenario: Markera som läst ger notis om mappen och mejlet
    Given the client subscribes to "mailbox://INBOX, email://INBOX/42"
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, email://INBOX/42"

  Scenario: Flytt ger notis om källmappen, målmappen och mejlet
    Given the client subscribes to "mailbox://INBOX, mailbox://Archive, email://INBOX/42"
    When the client calls move_email with uid "42" from "INBOX" to "Archive"
    Then the client should get notifications about "mailbox://INBOX, mailbox://Archive, email://INBOX/42"

  Scenario: Radering till papperskorgen ger notis om mappen och Trash
    Given the client subscribes to "mailbox://INBOX, mailbox://Trash"
    When the client calls delete_email with uid "42" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, mailbox://Trash"

  Scenario: En ny mapp ger notis om mapplistan
    Given the client subscribes to "mailboxes://"
    When the client calls create_folder with the name "Folders/Kunder"
    Then the client should get notifications about "mailboxes://"

  Scenario: Namnbyte ger notis om mapplistan och båda mapparna
    Given the client subscribes to "mailboxes://, mailbox://Folders%2FA, mailbox://Folders%2FB"
    When the client renames the folder "Folders/A" to "Folders/B"
    Then the client should get notifications about "mailboxes://, mailbox://Folders%2FA, mailbox://Folders%2FB"

  Scenario: Ett skickat mejl ger notis om Sent
    Given the client subscribes to "mailbox://Sent"
    When the client sends an email with send_email
    Then the client should get notifications about "mailbox://Sent"

  Scenario: Med en lista UID:n notifieras bara de som ändrades
    Given the client subscribes to "mailbox://INBOX, email://INBOX/1, email://INBOX/2"
    And the flag change succeeds for UID "1" but fails for UID "2"
    When the client calls mark_email_read with the uid list "1, 2" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, email://INBOX/1"

  Scenario: Ett misslyckat verktygsanrop ger ingen notis
    Given the client subscribes to "mailbox://INBOX, email://INBOX/42"
    And Bridge refuses the flag change
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the call should fail
    And the client should not get any notification

  Scenario: Läsande verktyg ger ingen notis
    Given the client subscribes to "mailbox://INBOX"
    When the client calls list_emails in the mailbox "INBOX"
    Then the client should not get any notification

  Scenario: En session som inte läser fördröjer inte verktygssvaret
    Given the client subscribes to "mailbox://INBOX"
    And the notifications to the subscribers hang
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the tool response should come without waiting for the notifications

  Scenario: Resursbeskrivningarna säger vad som notifieras
    When the client lists the resource templates
    Then the description of "mailbox" should mention "PROTONMAIL_WATCH_MAILBOXES" and "andra klienter"
    And the description of "email" should mention "serverns egna verktyg" and "andra klienter"
