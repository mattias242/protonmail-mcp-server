Feature: Vidarebefordra e-post
  Som en MCP-klient som vidarebefordrar mejl
  vill jag att innehåll, bilagor och kopiemottagare följer med
  så att mottagaren får hela originalet.

  Scenario: Ett nyhetsbrev med bara HTML vidarebefordras med sitt innehåll
    Given my account is "me@proton.me"
    And a newsletter with UID "60" that only has the HTML content "<p>Viktigt innehåll</p>"
    When I forward the email with UID "60" to "bo@example.se" with the text "Läs detta"
    Then the forwarded text should contain "Läs detta"
    And the forwarded text should contain "Viktigt innehåll"
    And the forwarded HTML version should contain "<p>Viktigt innehåll</p>"

  Scenario: Bilagorna följer med när ett mejl vidarebefordras
    Given my account is "me@proton.me"
    And an email with UID "61" with the attachment "räkning.pdf" of the type "application/pdf"
    When I forward the email with UID "61" to "bo@example.se" with the text "Se bilaga"
    Then the forwarded email should have the attachment "räkning.pdf" of the type "application/pdf" with the same content
    And the forwarded text should contain "Fakturan bifogas"

  Scenario: Vidarebefordra med kopia och hemlig kopia
    Given my account is "me@proton.me"
    And an email with UID "62" from "anna@example.se" with the subject "SV: Avtal"
    When I forward the email with UID "62" to "bo@example.se" with a copy to "cia@example.se" and a blind copy to "arkiv@example.se"
    Then the reply's subject should be "Fwd: Avtal"
    And the reply should go to "bo@example.se"
    And the reply should have a copy to "cia@example.se"
    And the SMTP recipients should be "bo@example.se, cia@example.se, arkiv@example.se"
    And the reply should lack the header "Bcc"
