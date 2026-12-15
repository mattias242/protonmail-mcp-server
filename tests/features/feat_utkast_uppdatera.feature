Feature: Update a draft
  As a user who reviews Claude's drafts
  I want to be able to ask Claude to change a draft
  so that Drafts contains the new version and not both.

  Background:
    Given my account is "me@proton.me"
    And a draft in Drafts to "asa@example.se" with the subject "Offert" and the text "Första versionen"

  Scenario: The draft is replaced by the new version
    When I update the draft to "asa@example.se" with the subject "Offert v2" and the text "Andra versionen"
    Then Drafts should contain 1 drafts
    And the draft's subject should be "Offert v2"
    And the draft's text should contain "Andra versionen"
    And the old draft should have been moved to Trash with UID MOVE on its UID
    And no email should have been sent
    And the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: If saving fails the old draft is left untouched
    Given Bridge answers NO to "APPEND"
    When I update the draft to "asa@example.se" with the subject "Offert v2" and the text "Andra versionen"
    Then the call should fail with the message "Sparandet av utkastet i Drafts misslyckades"
    And Drafts should contain 1 drafts
    And the draft's subject should be "Offert"
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: A draft that does not exist cannot be updated
    When I update the draft with UID "999" to "asa@example.se" with the subject "x" and the text "y"
    Then the call should fail with the message "Inget meddelande med UID 999 i Drafts"
    And Drafts should contain 1 drafts
    And no APPEND should have been sent

  Scenario: An invalid address changes nothing
    When I update the draft to "inte-en-adress" with the subject "Offert v2" and the text "Andra versionen"
    Then the call should fail with the message "Ogiltig e-postadress"
    And the draft's subject should be "Offert"
    And no APPEND should have been sent
