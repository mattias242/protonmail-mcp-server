Feature: The Bridge password never ends up in the log on a misconfiguration
  As a user who runs the server in Claude Desktop
  I want a configuration error not to write the password in plain text
  since stderr is saved in a log file on disk.

  Scenario: The username is missing but the password is set
    Given PROTONMAIL_PASSWORD is "HEMLIGT-bridge-losen" and PROTONMAIL_USERNAME is missing
    When the server starts
    Then the start should fail with a configuration error that mentions "username"
    And the log should not contain "HEMLIGT-bridge-losen"
    And the error message should not contain "HEMLIGT-bridge-losen"
