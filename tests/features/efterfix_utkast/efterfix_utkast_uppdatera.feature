Feature: Update reply and forward drafts without losing anything
  As a user who lets Claude rewrite a draft
  I want the threading, the attachments and the inline images to come along to the new version
  and the old version to end up in the Trash instead of being deleted
  so that the reply stays in the thread and nothing is lost if something went wrong.

  Background:
    Given my account is "me@proton.me"
    And an email in INBOX from "Anna <anna@example.se>" with the subject "Offert" and the attachment "offert.pdf"

  Scenario: A reply draft stays in the thread after the update
    Given a reply draft to the email in INBOX
    When I update the draft to "anna@example.se" with the subject "Re: Offert" and the text "Ny svarstext"
    Then the new draft's "In-Reply-To" should be the original's Message-ID
    And the new draft's "References" should contain the original's Message-ID
    And the draft's text should contain "Ny svarstext"
    And the response should say that the headers "In-Reply-To, References" were kept

  Scenario: A forward draft keeps the original's attachment unchanged
    Given a forward draft of the email in INBOX to "bo@example.se"
    When I update the draft to "bo@example.se" with the subject "Fwd: Offert" and the text "FYI, se bilagan"
    Then the draft should have the attachment "offert.pdf" with the original's content
    And the draft's text should contain "FYI, se bilagan"
    And the response should say that the attachment "offert.pdf" was kept

  Scenario: An inline image stays next to the HTML version that shows it
    Given a draft in Drafts with HTML that shows the inline image "logo.png"
    When I update the draft with the text "Ny text" and HTML that shows the same image
    Then the image "logo.png" should be in the same multipart/related as the HTML part

  Scenario: Without an HTML version the inline image becomes an ordinary attachment
    Given a draft in Drafts with HTML that shows the inline image "logo.png"
    When I update the draft to "asa@example.se" with the subject "Logga" and the text "Bara text nu"
    Then the draft should have the attachment "logo.png"

  Scenario: The old draft is moved to Trash and not deleted
    Given a reply draft to the email in INBOX
    When I update the draft to "anna@example.se" with the subject "Re: Offert" and the text "Ny svarstext"
    Then Drafts should contain 1 drafts
    And the old draft should be in Trash
    And no UID STORE or UID EXPUNGE should have been sent
    And the response should say that the old draft was moved to "Trash"

  Scenario: The old draft's own internal Proton reference does not come along
    Given a draft from Proton with the internal id "utkast-1" that replies to "<orig-1@example.se>"
    When I update the draft to "anna@example.se" with the subject "Re: Offert" and the text "Ny svarstext"
    Then the new draft's "References" should be "<orig-1@example.se> <orig-pm@protonmail.internalid>"
    And the new draft's "In-Reply-To" should be "<orig-1@example.se>"

  Scenario Outline: If the move of the old draft is interrupted the response says the new one is already saved
    Given a reply draft to the email in INBOX
    And Bridge <avbrott> on UID MOVE
    When I update the draft to "anna@example.se" with the subject "Re: Offert" and the text "Ny svarstext"
    Then the call should fail with the message "Det nya utkastet sparades i Drafts"
    And the error should give the new draft's UID and Message-ID
    And the error should say that update_draft must not be run again
    And Drafts should contain 2 drafts

    Examples:
      | avbrott                   |
      | inte svarar i tid         |
      | tappar anslutningen       |
