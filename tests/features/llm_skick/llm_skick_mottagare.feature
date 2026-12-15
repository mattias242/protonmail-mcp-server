Feature: Tillåtna mottagare (PROTONMAIL_ALLOWED_RECIPIENTS)
  Som användare som låter en LLM skicka e-post åt mig
  vill jag kunna begränsa vilka adresser och domäner den får skicka till
  så att en promptinjektion inte kan skicka mina mejl till en främling.

  Scenario: Mejl till en tillåten domän skickas
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se, chef@firma.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a copy to "chef@firma.se"
    Then the email should have been sent to "anna@exempel.se, chef@firma.se"

  Scenario: En enda otillåten mottagare stoppar hela skicket
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a copy to "eva@annat.se"
    Then the call should be refused with an error that mentions "eva@annat.se"
    And the error should not mention "anna@exempel.se" as not allowed
    And Bridge should not have been contacted

  Scenario: Hemlig kopia kontrolleras också
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a blind copy to "spion@ond.example"
    Then the call should be refused with an error that mentions "spion@ond.example"
    And Bridge should not have been contacted

  Scenario: Domänen jämförs utan hänsyn till skiftläge
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@Exempel.SE"
    When the code directly in the SMTP client sends an email to "anna@EXEMPEL.se"
    Then the email should have been sent to "anna@EXEMPEL.se"

  Scenario: En adress i listan tillåter bara exakt den adressen
    Given an SMTP client for an account with the setting "allowed_recipients" set to "bo@exempel.se"
    When the code directly in the SMTP client sends an email to "bob@exempel.se" with a copy to "bo@exempel.se.ond.example"
    Then the call should be refused with an error that mentions "bob@exempel.se"
    And the error should mention "bo@exempel.se.ond.example"

  Scenario: Internationaliserade domännamn jämförs i punycode
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exämple.se"
    When the code directly in the SMTP client sends an email to "user@xn--exmple-cua.se" with a copy to "van@EXÄMPLE.se"
    Then the email should have been sent to "user@xn--exmple-cua.se, van@xn--exmple-cua.se"

  Scenario: Utkast som skickas med send_draft kontrolleras
    Given the server runs with the setting "allowed_recipients" set to "@exempel.se"
    And Drafts has the draft with UID "7" to "anna@exempel.se" and a blind copy to "spion@ond.example"
    When the LLM calls the tool "send_draft"
    Then the call should be refused with an error that mentions "spion@ond.example"
    And no email should have been sent

  Scenario: Vidarebefordran kontrolleras
    Given the server runs with the setting "allowed_recipients" set to "@exempel.se"
    And INBOX has an email with UID "5" from "kund@exempel.se"
    When the LLM forwards UID "5" in "INBOX" to "extern@annat.se"
    Then the call should be refused with an error that mentions "extern@annat.se"
    And no email should have been sent

  Scenario: En felskriven post i listan stoppar servern vid start
    When the setting "allowed_recipients" is read as "@exempel.se, inte en adress"
    Then the setting should be rejected with an error that mentions "inte en adress"
