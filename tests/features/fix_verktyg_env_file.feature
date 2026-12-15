Feature: Settings are found whatever the working directory
  As a user who starts the server with uv run --project from another directory
  I want the project's .env to be read anyway
  so that the server does not die at start-up with a validation error the client never sees.

  Scenario: The project root's .env is read when the server is started from another directory
    Given a project directory whose .env has the user name "rot@proton.me"
    And the working directory is another directory without .env
    When the settings are loaded
    Then the user name should be "rot@proton.me"

  Scenario: A .env in the working directory takes precedence over the project root's
    Given a project directory whose .env has the user name "rot@proton.me"
    And the working directory has a .env with the user name "cwd@proton.me"
    When the settings are loaded
    Then the user name should be "cwd@proton.me"
