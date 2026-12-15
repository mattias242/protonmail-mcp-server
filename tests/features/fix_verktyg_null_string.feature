Feature: The string "null" is a search term, not an omitted filter
  As an MCP client
  I want search_emails to search for exactly the text I send
  so that a subject like "null" does not silently become a search without a subject filter.

  Scenario: A search on the subject "null" passes the word on as a filter
    Given I am connected to the mailbox
    When I search in INBOX with subject "null"
    Then the IMAP search should get subject "null"

  Scenario: An explicit null still means no filter
    Given I am connected to the mailbox
    When I search in INBOX with from_addr set to JSON null
    Then the IMAP search should get from_addr None
