Feature: Skicka ett godkänt utkast
  Som en användare som har granskat ett utkast
  vill jag kunna be Claude skicka just det utkastet
  så att mottagarna får exakt det jag godkände och utkastet försvinner ur Drafts.

  Background:
    Given my account is "me@proton.me"

  Scenario: Utkastet skickas till alla mottagare och tas bort ur Drafts
    Given a draft created to "Åsa Öberg <asa@example.se>" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, cc@example.se, hemlig@example.se"
    And the sent email should lack the header "Bcc"
    And the sent email should have the draft's subject, text and Message-ID
    And Drafts should contain 0 drafts
    And the response should say that the email was sent and the draft was removed

  Scenario: Misslyckas skicket ligger utkastet kvar
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And the SMTP server refuses every recipient
    When I send the draft
    Then the call should fail
    And Drafts should contain 1 drafts
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: Vägrar servern bara några mottagare ligger utkastet kvar och felet säger vilka
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And the SMTP server refuses "cc@example.se"
    When I send the draft
    Then the call should fail with the message "vägrade 1"
    And Drafts should contain 1 drafts

  Scenario: Går utkastet inte att ta bort efter skicket sägs det tydligt
    Given a draft created to "asa@example.se" with a copy to "cc@example.se" and a blind copy to "hemlig@example.se"
    And Bridge answers NO to "EXPUNGE"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, cc@example.se, hemlig@example.se"
    And the response should say that the email was sent but the draft remains

  Scenario: Ett utkast som inte finns kan inte skickas
    When I send the draft with UID "999"
    Then the call should fail with the message "Inget utkast med UID 999 i Drafts"
    And no email should have been sent

  Scenario: Ett utkast utan mottagare skickas inte
    Given a draft in Drafts without recipients
    When I send the draft
    Then the call should fail with the message "saknar mottagare"
    And no email should have been sent
    And Drafts should contain 1 drafts
