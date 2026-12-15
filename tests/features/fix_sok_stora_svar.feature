Feature: Searches with many hits do not lock the server
  As an MCP client
  I want to be able to search in a mailbox with thousands of hits
  without a giant FETCH response crashing the IMAP parsing and locking the server.

  Scenario: Metadata is fetched in parts
    Given a search matches 450 emails
    When I search for the subject "Brev" with max_results 200
    Then I should get the 200 newest hits
    And the metadata should have been fetched with at least 2 FETCH commands
    And no FETCH command should have covered more than 200 emails

  Scenario: The number of hits has a cap that shows in the tool's schema
    When I read the schema for search_emails
    Then max_results should have the default 50 and be limited to 1–200

  Scenario: A max_results that is too large is rejected
    Given a search matches 450 emails
    When I call search_emails with max_results 3000
    Then the call should be rejected without anything being fetched
