Feature: En adress som inte går att bygga ett mejl av ger ett begripligt fel utan läcka
  Som användare som låter en LLM skicka med hemlig kopia
  vill jag att en trasig adress ger felet "Ogiltig e-postadress"
  och att den hemliga adressen inte skrivs i serverns logg (stderr) som ett stackspår.

  Scenario: En trasig Bcc-adress vägras som ogiltig, utan stackspår i loggen
    Given an SMTP client for an account without limits
    When the LLM sends an email to "a@b.se" with a blind copy '"<hemlig.chef\"@firma.se'
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And the error should not be an unexpected error
    And the server's log should not contain "hemlig.chef"
    And Bridge should not have been contacted

  Scenario: Ett utkast med en trasig Bcc-adress sparas inte
    Given an SMTP client for an account without limits
    When the LLM creates a draft to "a@b.se" with a blind copy '"<hemlig.chef\"@firma.se'
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And the server's log should not contain "hemlig.chef"
    And Bridge should not have been contacted
