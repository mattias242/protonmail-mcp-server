Feature: Integration tests run only when asked for
  As a developer who runs "uv run pytest" to see that everything is green
  I want tests against the real Bridge to run only when I explicitly ask for it
  since test_smtp.py sends a real email when .env exists.

  Scenario: pytest without a filter does not collect integration tests
    When I collect the tests with "pytest"
    Then no collected test should be in tests/integration
    And unit tests should have been collected

  Scenario: pytest -m integration collects the integration tests
    When I collect the tests with "pytest -m integration"
    Then tests/integration/test_smtp.py should have been collected
    And no collected test should be outside tests/integration
