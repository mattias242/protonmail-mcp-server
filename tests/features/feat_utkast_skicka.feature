Feature: Send an approved draft
  As a user who has reviewed a draft
  I want to be able to ask Claude to send exactly that draft
  so that the recipients get exactly what I approved and the draft disappears from Drafts.

  Background:
    Given my account is "me@proton.me"

  Scenario: The draft is sent to all recipients and removed from Drafts
    Given a draft created to "Åsa Öberg <asa@example.se>" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, cc@example.se, hemlig@example.se"
    And the sent email should lack the header "Bcc"
    And the sent email should have the draft's subject, text and Message-ID
    And Drafts should contain 0 drafts
    And the response should say that the email was sent and the draft was removed

  Scenario: If the send fails the draft stays
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And the SMTP server refuses every recipient
    When I send the draft
    Then the call should fail
    And Drafts should contain 1 drafts
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: If the server refuses only some recipients the draft stays and the error says which
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And the SMTP server refuses "cc@example.se"
    When I send the draft
    Then the call should fail with the message "vägrade 1"
    And Drafts should contain 1 drafts

  Scenario: If the draft cannot be removed after the send it is said clearly
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And Bridge answers NO to "EXPUNGE"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, cc@example.se, hemlig@example.se"
    And the response should say that the email was sent but the draft remains

  Scenario: A draft that does not exist cannot be sent
    When I send the draft with UID "999"
    Then the call should fail with the message "Inget utkast med UID 999 i Drafts"
    And no email should have been sent

  Scenario: A draft without recipients is not sent
    Given a draft in Drafts without recipients
    When I send the draft
    Then the call should fail with the message "saknar mottagare"
    And no email should have been sent
    And Drafts should contain 1 drafts
