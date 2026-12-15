Feature: Error messages in the configured language (PROTONMAIL_LANGUAGE)
  As a user who has the server in English
  I want to understand why a tool was refused or failed,
  so that I can correct the call or the setting myself.

  Scenario: The default language gives Swedish error messages
    Given the server runs with error messages without a language setting
    And the account is read-only
    When the LLM moves an email
    Then the error should start with "Kontot är skrivskyddat för den här servern"

  Scenario: In English a refusal is English
    Given the server runs with error messages in the language "en"
    And the account is read-only
    When the LLM moves an email
    Then the error should start with "The account is read-only for this server"
    And the error should mention "PROTONMAIL_READ_ONLY=true"
    And the error should mention "move_email"

  Scenario: In English a validation error is English and the value unchanged
    Given the server runs with error messages in the language "en"
    When the LLM reads an email with UID "12a"
    Then the error should mention "Invalid UID"
    And the error should mention "12a"

  Scenario: In English the error when Bridge cannot be reached is English
    Given the server runs with error messages in the language "en"
    And Bridge cannot be reached
    When the LLM lists the mailboxes
    Then the error should mention "Cannot reach ProtonMail Bridge"
    And the error should mention "Start the Bridge app"
    And the error should not mention "Kan inte nå"
