Feature: Uppdatera ett utkast
  Som en användare som granskar Claudes utkast
  vill jag kunna be Claude ändra ett utkast
  så att Drafts innehåller den nya versionen och inte båda.

  Background:
    Given my account is "me@proton.me"
    And a draft in Drafts to "asa@example.se" with the subject "Offert" and the text "Första versionen"

  Scenario: Utkastet ersätts av den nya versionen
    When I update the draft to "asa@example.se" with the subject "Offert v2" and the text "Andra versionen"
    Then Drafts should contain 1 drafts
    And the draft's subject should be "Offert v2"
    And the draft's text should contain "Andra versionen"
    And the old draft should have been moved to Trash with UID MOVE on its UID
    And no email should have been sent
    And the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: Misslyckas sparandet ligger det gamla utkastet kvar orört
    Given Bridge answers NO to "APPEND"
    When I update the draft to "asa@example.se" with the subject "Offert v2" and the text "Andra versionen"
    Then the call should fail with the message "Sparandet av utkastet i Drafts misslyckades"
    And Drafts should contain 1 drafts
    And the draft's subject should be "Offert"
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: Ett utkast som inte finns kan inte uppdateras
    When I update the draft with UID "999" to "asa@example.se" with the subject "x" and the text "y"
    Then the call should fail with the message "Inget meddelande med UID 999 i Drafts"
    And Drafts should contain 1 drafts
    And no APPEND should have been sent

  Scenario: En ogiltig adress ändrar ingenting
    When I update the draft to "inte-en-adress" with the subject "Offert v2" and the text "Andra versionen"
    Then the call should fail with the message "Ogiltig e-postadress"
    And the draft's subject should be "Offert"
    And no APPEND should have been sent
