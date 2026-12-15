Feature: Giltiga format och längder när ett brev hämtas
  Som en MCP-klient
  vill jag att get_email bara accepterar de format och längder som verktyget kan leverera
  så att jag får ett tydligt fel i stället för ett otrunkerat eller felräknat svar.

  Scenario: Ett okänt body_format avvisas
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "html"
    Then the call should be rejected with a validation error about "body_format"

  Scenario: Formatnamn är skiftlägeskänsliga
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "TEXT"
    Then the call should be rejected with a validation error about "body_format"

  Scenario: En negativ maxlängd avvisas
    Given the email with UID "456" is in INBOX
    When I fetch the email with max_length -5
    Then the call should be rejected with a validation error about "max_length"

  Scenario: Formatet stripped med maxlängd noll accepteras
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "stripped" and max_length 0
    Then the email should be returned with the subject line "Test subject"
