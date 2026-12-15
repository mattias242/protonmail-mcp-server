Feature: Server errors during search show up as errors
  As an MCP client
  I want the server's error message when a search fails
  instead of an empty list that looks like "no hits".

  Scenario: The server rejects the search command
    Given the server answers "BAD" with the text "[Error offset=35]: expected - after year" to SEARCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "expected - after year"

  Scenario: The server refuses the search
    Given the server answers "NO" with the text "mailbox is busy" to SEARCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "mailbox is busy"

  Scenario: The server refuses to fetch metadata for the hits
    Given SEARCH matches emails 1 and 2
    And the server answers "NO" with the text "fetch failed" to FETCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "fetch failed"

  Scenario: A search without hits is still an empty result
    Given SEARCH matches nothing
    When I search for unread emails in INBOX
    Then the result should be empty
