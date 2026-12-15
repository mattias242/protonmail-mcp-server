Feature: Internationella domännamn med ß och ς går till rätt domän (IDNA2008)
  Som användare som mejlar till en tysk eller grekisk domän med ß eller ς
  vill jag att mejlet levereras till exakt den domän jag skrev
  så att det inte tyst hamnar hos en annan organisation (straße.de är inte strasse.de).

  Scenario: Mejl till en domän med ß går till domänens egen punycode
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "info@straße.de"
    Then the email should have been sent to "info@xn--strae-oqa.de"

  Scenario: Mejl till en grekisk domän med slutsigma går till rätt domän
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "info@σόλος.gr"
    Then the email should have been sent to "info@xn--wxaijb9b.gr"

  Scenario: En domänpost med ß tillåter just den domänen
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@straße.de"
    When the code directly in the SMTP client sends an email to "x@straße.de"
    Then the email should have been sent to "x@xn--strae-oqa.de"

  Scenario: En domänpost med ß tillåter inte domänen med ss
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@straße.de"
    When the code directly in the SMTP client sends an email to "x@strasse.de"
    Then the call should be refused with an error that mentions "x@strasse.de"
    And Bridge should not have been contacted
