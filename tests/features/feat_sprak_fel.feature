Feature: Felmeddelanden på inställt språk (PROTONMAIL_LANGUAGE)
  Som användare som har servern på engelska
  vill jag förstå varför ett verktyg vägrades eller misslyckades,
  så att jag kan rätta anropet eller inställningen själv.

  Scenario: Standardspråket ger svenska felmeddelanden
    Given the server runs with error messages without a language setting
    And the account is read-only
    When the LLM moves an email
    Then the error should start with "Kontot är skrivskyddat för den här servern"

  Scenario: På engelska är en vägran engelsk
    Given the server runs with error messages in the language "en"
    And the account is read-only
    When the LLM moves an email
    Then the error should start with "The account is read-only for this server"
    And the error should mention "PROTONMAIL_READ_ONLY=true"
    And the error should mention "move_email"

  Scenario: På engelska är ett valideringsfel engelskt och värdet oförändrat
    Given the server runs with error messages in the language "en"
    When the LLM reads an email with UID "12a"
    Then the error should mention "Invalid UID"
    And the error should mention "12a"

  Scenario: På engelska är felet när Bridge inte går att nå engelskt
    Given the server runs with error messages in the language "en"
    And Bridge cannot be reached
    When the LLM lists the mailboxes
    Then the error should mention "Cannot reach ProtonMail Bridge"
    And the error should mention "Start the Bridge app"
    And the error should not mention "Kan inte nå"
