Feature: Replies and forwards as drafts
  As a user who lets Claude phrase replies
  I want the reply or the forward to be put as a draft in Drafts
  with the same recipients, subject and threading as if it had been sent directly,
  so that I can review it before it goes out.

  Background:
    Given my account is "me@proton.me"
    And an email in INBOX from "Anna Ek <anna@example.se>" to "me@proton.me" with a copy to "cc@example.se" and the subject "Möte"

  Scenario: A reply draft gets recipients, a Re: subject, threading and a quote
    When I create a reply draft to the email in INBOX with the text "Det passar bra"
    Then Drafts should contain 1 drafts
    And the draft's header "To" should contain "Anna Ek" with the address "anna@example.se"
    And the draft should lack the header "Cc"
    And the draft's subject should be "Re: Möte"
    And the draft's header "In-Reply-To" should be the original's Message-ID
    And the draft's text should contain "Det passar bra"
    And the draft's text should contain "> Originaltext"
    And no email should have been sent
    And the response should give the mailbox "Drafts", the draft's UID and its Message-ID

  Scenario: Reply all as a draft includes the copy recipients
    When I create a reply-all draft to the email in INBOX with the text "Hej alla"
    Then the draft's header "Cc" should contain "" with the address "cc@example.se"
    And no email should have been sent

  Scenario: A reply draft is identical to the reply that reply_to_email sends
    When I create a reply draft to the email in INBOX with the text "Det passar bra"
    And I reply directly to the email in INBOX with the text "Det passar bra"
    Then the draft and the sent reply should have the same recipients, subject, threading and text

  Scenario: A forward draft gets a Fwd: subject and the original with attachments
    Given the email in INBOX has the attachment "faktura.pdf"
    When I create a forward draft of the email in INBOX to "bob@example.com" with the text "Se nedan"
    Then the draft's header "To" should contain "" with the address "bob@example.com"
    And the draft's subject should be "Fwd: Möte"
    And the draft's text should contain "Se nedan"
    And the draft's text should contain "Forwarded message"
    And the draft should have the attachment "faktura.pdf"
    And no email should have been sent

  Scenario: A reply draft to an email that does not exist gives an error
    When I create a reply draft to UID "999" in INBOX with the text "Hej"
    Then the call should fail with the message "Inget meddelande med UID 999 i INBOX"
    And Drafts should contain 0 drafts
