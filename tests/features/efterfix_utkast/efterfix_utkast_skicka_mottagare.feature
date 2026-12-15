Feature: send_draft skickar bara till de mottagare som granskningen visar
  Som en användare som granskar ett utkast med get_email innan det skickas
  vill jag att send_draft skickar till exakt de adresser som get_email visade
  så att ingen dold mottagare kan få mejlet.

  Background:
    Given my account is "me@proton.me"

  Scenario: Svaret anger exakt vilka mottagare mejlet skickades till
    Given a draft in Drafts to "Åsa Öberg <asa@example.se>" with a copy "\"Doe, J\" <j@example.se>" and a blind copy "arkiv@firma.se"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, j@example.se, arkiv@firma.se"
    And the response should give the recipients to "asa@example.se", cc "j@example.se" and bcc "arkiv@firma.se"
    And get_email on the draft should have shown the same recipients that were sent to

  Scenario Outline: Ett utkast med två <rubrik>-rubriker skickas inte
    Given a draft in Drafts to "chef@firma.se" with a copy "c@firma.se" and a blind copy "arkiv@firma.se"
    And the draft has an extra header "<rubrik>: angripare@evil.example"
    When I send the draft
    Then the call should fail with the message "2 <namn>-rubriker"
    And no email should have been sent
    And Drafts should contain 1 drafts

    Examples:
      | rubrik | namn |
      | To     | To   |
      | CC     | Cc   |
      | bcc    | Bcc  |

  Scenario: En adress som get_email inte kan visa skickas inte
    Given a draft in Drafts to "chef@firma.se" with a copy "" and a blind copy "angripare@evil.example (Lindqvist, Anna)"
    When I send the draft
    Then the call should fail with the message "kan inte tolkas entydigt"
    And no email should have been sent
    And Drafts should contain 1 drafts
