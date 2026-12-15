Feature: Gränser för antal mottagare och skick per timme
  Som användare som låter en LLM skicka e-post åt mig
  vill jag att antalet mottagare per mejl och antalet skick per timme är begränsat
  så att en skenande loop eller en promptinjektion inte kan göra massutskick.

  Scenario: Ett mejl till fler mottagare än gränsen vägras
    Given an SMTP client for an account with the setting "max_recipients" set to "3"
    When the code sends an email to 4 different recipients
    Then the call should be refused with an error that mentions "PROTONMAIL_MAX_RECIPIENTS"
    And the error should mention "4 mottagare"
    And Bridge should not have been contacted

  Scenario: Ett mejl till precis så många mottagare som gränsen skickas
    Given an SMTP client for an account with the setting "max_recipients" set to "3"
    When the code sends an email to 3 different recipients
    Then the tool should answer without an error

  Scenario: Standardgränsen är 50 mottagare per mejl
    Given an SMTP client for an account without limits
    When the code sends an email to 51 different recipients
    Then the call should be refused with an error that mentions "högst 50"

  Scenario: När timgränsen är nådd vägras nästa skick och felet säger när det går igen
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "2"
    When the code sends 2 emails in a row
    And 10 minutes pass
    And the code sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_MAX_SENDS_PER_HOUR"
    And the error should mention "om 50 minuter"
    And only 2 emails should have been sent

  Scenario: Gränsen glider — en timme efter det första skicket går det igen
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "2"
    When the code sends 2 emails in a row
    And 61 minutes pass
    And the code sends an email to "anna@exempel.se"
    Then the tool should answer without an error
    And only 3 emails should have been sent

  Scenario: Ett vägrat skick räknas inte mot timgränsen
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "1"
    And the setting "allowed_recipients" is set to "@exempel.se"
    When the code sends an email to "ond@annat.se"
    And the code sends an email to "anna@exempel.se"
    Then the tool should answer without an error
    And only 1 emails should have been sent
