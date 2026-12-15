Feature: International domain names with ß and ς go to the right domain (IDNA2008)
  As a user who emails a German or Greek domain with ß or ς
  I want the email to be delivered to exactly the domain I wrote
  so that it does not silently end up with another organisation (straße.de is not strasse.de).

  Scenario: An email to a domain with ß goes to the domain's own punycode
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "info@straße.de"
    Then the email should have been sent to "info@xn--strae-oqa.de"

  Scenario: An email to a Greek domain with a final sigma goes to the right domain
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "info@σόλος.gr"
    Then the email should have been sent to "info@xn--wxaijb9b.gr"

  Scenario: A domain entry with ß allows exactly that domain
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@straße.de"
    When the code directly in the SMTP client sends an email to "x@straße.de"
    Then the email should have been sent to "x@xn--strae-oqa.de"

  Scenario: A domain entry with ß does not allow the domain with ss
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@straße.de"
    When the code directly in the SMTP client sends an email to "x@strasse.de"
    Then the call should be refused with an error that mentions "x@strasse.de"
    And Bridge should not have been contacted
