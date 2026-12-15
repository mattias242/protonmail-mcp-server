Feature: Integrationstester körs bara när man ber om dem
  Som utvecklare som kör "uv run pytest" för att se att allt är grönt
  vill jag att tester mot riktiga Bridge bara körs när jag uttryckligen ber om det
  eftersom test_smtp.py skickar ett riktigt mejl när .env finns.

  Scenario: pytest utan filter samlar inte in integrationstester
    When I collect the tests with "pytest"
    Then no collected test should be in tests/integration
    And unit tests should have been collected

  Scenario: pytest -m integration samlar in integrationstesterna
    When I collect the tests with "pytest -m integration"
    Then tests/integration/test_smtp.py should have been collected
    And no collected test should be outside tests/integration
