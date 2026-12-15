Feature: Create drafts instead of sending directly
  As a user who lets Claude write emails
  I want Claude to be able to put the email as a draft in Drafts
  so that I can review it in Proton before anything is sent.

  Background:
    Given my account is "me@proton.me"

  Scenario: A new draft ends up in Drafts and is not sent
    When I create a draft to "Åsa Öberg <asa@example.se>" with the subject "Offert" and the text "Hej Åsa"
    Then Drafts should contain 1 drafts
    And the draft should have the flags "\Draft \Seen"
    And the draft's header "To" should contain "Åsa Öberg" with the address "asa@example.se"
    And the draft's subject should be "Offert"
    And the draft's text should contain "Hej Åsa"
    And no email should have been sent
    And the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: A blind copy is saved in the draft so that it shows in the review
    When I create a draft to "bob@example.com" with a blind copy to "hemlig@example.se"
    Then the draft's header "Bcc" should contain "" with the address "hemlig@example.se"
    And no email should have been sent

  Scenario: The UID is found via Message-ID when Bridge does not answer with APPENDUID
    Given Bridge does not answer with APPENDUID
    When I create a draft to "Åsa Öberg <asa@example.se>" with the subject "Offert" and the text "Hej Åsa"
    Then the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: An invalid address gives an error and no draft is created
    When I create a draft to "inte-en-adress" with the subject "Offert" and the text "Hej"
    Then the call should fail with the message "Ogiltig e-postadress"
    And Drafts should contain 0 drafts

  Scenario: Bridge refuses to save the draft
    Given Bridge answers NO to "APPEND"
    When I create a draft to "asa@example.se" with the subject "Offert" and the text "Hej"
    Then the call should fail with the message "Sparandet av utkastet i Drafts misslyckades"
    And Drafts should contain 0 drafts
