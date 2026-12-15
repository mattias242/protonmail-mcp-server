Feature: The same recipient gets the email once, and the limit counts what is sent
  As a user who has limited the number of recipients per email
  I want the limit to count exactly the recipients Bridge gets
  so that an LLM cannot send the same email many times by repeating an address.

  Scenario: Repeated addresses and case variants become a single recipient
    Given an SMTP client for an account with the setting "max_recipients" set to "1"
    When the code directly in the SMTP client sends an email to the addresses "victim@x.se, victim@x.se, Victim@x.se, VICTIM@X.SE, vIcTiM@x.se"
    Then the email should have been sent to "victim@x.se"

  Scenario: An address in both To and Bcc gets the email once
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to the addresses "anna@exempel.se, bo@exempel.se" with a blind copy to "ANNA@exempel.se"
    Then the email should have been sent to "anna@exempel.se, bo@exempel.se"

  Scenario: Different addresses are still counted separately
    Given an SMTP client for an account with the setting "max_recipients" set to "1"
    When the code directly in the SMTP client sends an email to the addresses "anna@exempel.se, bo@exempel.se, anna@exempel.se"
    Then the call should be refused with an error that mentions "2 mottagare"
    And Bridge should not have been contacted

  Scenario: An unreasonably long recipient list is refused before it is processed, even without a limit
    Given an SMTP client for an account with the setting "max_recipients" set to "0"
    When the code directly in the SMTP client sends an email to 5000 addresses
    Then the call should be refused with an error that mentions "för många adresser"
    And Bridge should not have been contacted
