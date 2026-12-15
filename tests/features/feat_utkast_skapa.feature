Feature: Skapa utkast i stället för att skicka direkt
  Som en användare som låter Claude skriva mejl
  vill jag att Claude kan lägga mejlet som ett utkast i Drafts
  så att jag kan granska det i Proton innan något skickas.

  Background:
    Given my account is "me@proton.me"

  Scenario: Ett nytt utkast hamnar i Drafts och skickas inte
    When I create a draft to "Åsa Öberg <asa@example.se>" with the subject "Offert" and the text "Hej Åsa"
    Then Drafts should contain 1 drafts
    And the draft should have the flags "\Draft \Seen"
    And the draft's header "To" should contain "Åsa Öberg" with the address "asa@example.se"
    And the draft's subject should be "Offert"
    And the draft's text should contain "Hej Åsa"
    And no email should have been sent
    And the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: Hemlig kopia sparas i utkastet så att den syns vid granskningen
    When I create a draft to "bob@example.com" with a blind copy to "hemlig@example.se"
    Then the draft's header "Bcc" should contain "" with the address "hemlig@example.se"
    And no email should have been sent

  Scenario: UID:t hittas via Message-ID när Bridge inte svarar med APPENDUID
    Given Bridge does not answer with APPENDUID
    When I create a draft to "Åsa Öberg <asa@example.se>" with the subject "Offert" and the text "Hej Åsa"
    Then the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: En ogiltig adress ger fel och inget utkast skapas
    When I create a draft to "inte-en-adress" with the subject "Offert" and the text "Hej"
    Then the call should fail with the message "Ogiltig e-postadress"
    And Drafts should contain 0 drafts

  Scenario: Bridge vägrar spara utkastet
    Given Bridge answers NO to "APPEND"
    When I create a draft to "asa@example.se" with the subject "Offert" and the text "Hej"
    Then the call should fail with the message "Sparandet av utkastet i Drafts misslyckades"
    And Drafts should contain 0 drafts
