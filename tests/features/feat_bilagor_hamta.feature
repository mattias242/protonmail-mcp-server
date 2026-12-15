Feature: Hämta en bilaga ur ett mejl
  Som MCP-klient som ser en bilaga i get_email
  vill jag kunna spara den i bilagekatalogen eller läsa den direkt
  så att jag kan arbeta vidare med filen utan att öppna Proton.

  Background:
    Given an email with UID "42" in "INBOX" with a body and the attachments "faktura.pdf" and "anteckning.txt"

  Scenario: Bilagan sparas i bilagekatalogen
    When I fetch attachment 0 from the email "42" in "INBOX"
    Then the file "faktura.pdf" should exist in the attachment directory with the attachment's content
    And the response should give the path, the size, the type "application/pdf" and sha256

  Scenario: Att hämta samma bilaga två gånger skriver inte över den första filen
    When I fetch attachment 0 from the email "42" in "INBOX"
    And I fetch attachment 0 from the email "42" in "INBOX"
    Then the file "faktura (1).pdf" should exist in the attachment directory with the attachment's content
    And the file "faktura.pdf" should exist in the attachment directory with the attachment's content

  Scenario: En liten binär bilaga kan läsas direkt som base64
    When I fetch attachment 0 from the email "42" in "INBOX" without saving
    Then the response should contain the attachment base64-encoded
    And nothing should have been saved in the attachment directory

  Scenario: En textbilaga läses direkt som text
    When I fetch attachment 1 from the email "42" in "INBOX" without saving
    Then the response should contain the text "Räksmörgås på fredag"

  Scenario: En bilaga över gränsen kan inte läsas direkt
    Given the limit for direct reading is 4 bytes
    When I fetch attachment 0 from the email "42" in "INBOX" without saving
    Then the fetch should be rejected with an error that mentions "save=True"

  Scenario: Ett avsändarstyrt filnamn med sökväg kan inte skriva utanför katalogen
    Given an email with UID "7" in "INBOX" with an attachment called "../../../.zshrc"
    When I fetch attachment 0 from the email "7" in "INBOX"
    Then the file "zshrc" should exist in the attachment directory with the attachment's content
    And nothing should have been written outside the attachment directory

  Scenario: Ett index utanför listan ger ett begripligt fel
    When I fetch attachment 5 from the email "42" in "INBOX"
    Then the fetch should be rejected with an error that mentions "2 bilagor"

  Scenario: Ett UID som inte finns i mappen ger ett begripligt fel
    When I fetch attachment 0 from the email "99" in "INBOX"
    Then the fetch should be rejected with an error that mentions "Inget meddelande med UID 99"
