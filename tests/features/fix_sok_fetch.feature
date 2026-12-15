Feature: The search result contains only emails that were actually fetched
  As an MCP client
  I want every hit in a search result to be a real email with headers
  so that I do not get phantom emails or duplicates.

  Scenario: A flag change from another client during the search does not become a phantom email
    Given a search in INBOX matches emails 1 and 2 with UID "20" and "30"
    And the server sends an unsolicited flag change for UID "999" in the middle of the response
    When I search for unread emails
    Then the hits should have UID "30" och "20"

  Scenario: The same email twice in the response gives one hit
    Given a search in INBOX matches emails 1 and 2 with UID "20" and "30"
    And the server sends the email with UID "20" once more
    When I search for unread emails
    Then the hits should have UID "30" och "20"

  Scenario: The UID after the header data, as Bridge sends it on UID FETCH
    Given the server puts UID after the header data for the email with UID "11319"
    When I search for unread emails
    Then the hits should have UID "11319"
    And the hit should have the subject "Hej"
