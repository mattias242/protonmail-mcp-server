Feature: Inställningar hittas oavsett arbetskatalog
  Som användare som startar servern med uv run --project från en annan katalog
  vill jag att projektets .env läses ändå
  så att servern inte dör vid start med ett valideringsfel som klienten aldrig ser.

  Scenario: Projektrotens .env läses när servern startas från en annan katalog
    Given a project directory whose .env has the user name "rot@proton.me"
    And the working directory is another directory without .env
    When the settings are loaded
    Then the user name should be "rot@proton.me"

  Scenario: En .env i arbetskatalogen har företräde framför projektrotens
    Given a project directory whose .env has the user name "rot@proton.me"
    And the working directory has a .env with the user name "cwd@proton.me"
    When the settings are loaded
    Then the user name should be "cwd@proton.me"
