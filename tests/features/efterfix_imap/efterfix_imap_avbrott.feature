Feature: A disconnection in the middle of a call gives an understandable error at once
  As a user of the MCP server
  I want to know at once when the connection to Bridge breaks in the middle of a call,
  instead of waiting out the whole timeout and getting an incomprehensible error.

  Scenario: Bridge is restarted between the search and the fetch
    Given a Bridge that closes the connection after the answer to "SEARCH"
    When I search for unread messages with the timeout 5 seconds
    Then I should get an error saying that the connection broke
    And the error should come within 1 second

  Scenario: Bridge is closed instead of answering a flag change
    Given a Bridge that closes the connection instead of answering "UID STORE"
    When I mark email 1 as read with the timeout 5 seconds
    Then I should get an error saying that the connection broke
    And the error should come within 1 second

  Scenario: The next call connects again and works
    Given a Bridge that closes the connection after the answer to "SEARCH"
    When I search for unread messages with the timeout 5 seconds
    And I search for unread messages with the timeout 5 seconds again
    Then the second search should give 3 hits
