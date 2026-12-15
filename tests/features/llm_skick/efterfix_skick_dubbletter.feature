Feature: Samma mottagare får mejlet en gång, och gränsen räknar det som skickas
  Som användare som har begränsat antalet mottagare per mejl
  vill jag att gränsen räknar exakt de mottagare som Bridge får
  så att en LLM inte kan skicka samma mejl många gånger genom att upprepa en adress.

  Scenario: Upprepade adresser och skiftlägesvarianter blir en enda mottagare
    Given an SMTP client for an account with the setting "max_recipients" set to "1"
    When the code directly in the SMTP client sends an email to the addresses "victim@x.se, victim@x.se, Victim@x.se, VICTIM@X.SE, vIcTiM@x.se"
    Then the email should have been sent to "victim@x.se"

  Scenario: En adress i både To och Bcc får mejlet en gång
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to the addresses "anna@exempel.se, bo@exempel.se" with a blind copy to "ANNA@exempel.se"
    Then the email should have been sent to "anna@exempel.se, bo@exempel.se"

  Scenario: Olika adresser räknas fortfarande var för sig
    Given an SMTP client for an account with the setting "max_recipients" set to "1"
    When the code directly in the SMTP client sends an email to the addresses "anna@exempel.se, bo@exempel.se, anna@exempel.se"
    Then the call should be refused with an error that mentions "2 mottagare"
    And Bridge should not have been contacted

  Scenario: En orimligt lång mottagarlista vägras innan den bearbetas, även utan gräns
    Given an SMTP client for an account with the setting "max_recipients" set to "0"
    When the code directly in the SMTP client sends an email to 5000 addresses
    Then the call should be refused with an error that mentions "för många adresser"
    And Bridge should not have been contacted
