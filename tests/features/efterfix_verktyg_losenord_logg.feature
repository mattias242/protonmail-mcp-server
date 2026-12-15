Feature: Bridge-lösenordet hamnar aldrig i loggen vid felkonfiguration
  Som användare som kör servern i Claude Desktop
  vill jag att ett konfigurationsfel inte skriver lösenordet i klartext
  eftersom stderr sparas i en loggfil på disken.

  Scenario: Användarnamnet saknas men lösenordet är satt
    Given PROTONMAIL_PASSWORD is "HEMLIGT-bridge-losen" and PROTONMAIL_USERNAME is missing
    When the server starts
    Then the start should fail with a configuration error that mentions "username"
    And the log should not contain "HEMLIGT-bridge-losen"
    And the error message should not contain "HEMLIGT-bridge-losen"
