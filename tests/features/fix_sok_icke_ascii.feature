Feature: Sökning hittar ord med åäö och ord i kodade headers
  Som svensk användare
  vill jag kunna söka på ämnen och avsändare med å, ä och ö
  så att sökningen inte tyst svarar "inga träffar" på brev som finns.

  Bakgrund: Bridge jämför SUBJECT och FROM mot de okodade headervärdena.

  Scenario: Ett ord med ä i ett Q-kodat ämne hittas
    Given INBOX has the email with UID "11041" and the subject "=?utf-8?q?Svenska_Fj=C3=A4llklubben_oktober_2027?="
    And INBOX has the email with UID "11042" and the subject "Något annat"
    When I search for the subject "fjällklubben"
    Then the hits should be UID "11041"
    And the search should be complete

  Scenario: Ett ASCII-ord inuti ett B-kodat ämne hittas
    Given INBOX has the email with UID "7" and the subject "=?UTF-8?B?RmFrdHVyYSBmcsOlbiDDhWhsw6lucw==?="
    When I search for the subject "Faktura"
    Then the hits should be UID "7"

  Scenario: Ett avsändarnamn med Å hittas
    Given INBOX has the email with UID "8" from "=?utf-8?q?=C3=85sa_Str=C3=B6m?= <asa@example.se>"
    When I search for the sender "Åsa Ström"
    Then the hits should be UID "8"

  Scenario: Svaret säger till när inte alla brev kunde kontrolleras
    Given INBOX has 15 ordinary emails
    And at most 10 emails are checked locally
    When I search for the subject "ä"
    Then the search should not be complete
    And the response should explain that since or before can narrow the search

  Scenario: Äldre okodade träffar på ett ASCII-ord hittas fortfarande
    Given INBOX has the email with UID "500" and the subject "Kvitto 2019"
    And INBOX has 15 ordinary emails
    And at most 10 emails are checked locally
    When I search for the subject "kvitto"
    Then the hits should be UID "500"
