Feature: Sidindelning av e-postlistan
  Som en MCP-klient
  vill jag att list_emails avvisar orimliga sidparametrar och aldrig upprepar brev
  så att jag kan bläddra igenom en mapp utan dubbletter eller kryptiska fel.

  Scenario: Sidstorlek noll avvisas med ett tydligt valideringsfel
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 1 and page_size 0
    Then the call should be rejected with a validation error about "page_size"
    And no IMAP fetch should have been made

  Scenario: Sidstorlek över taket avvisas
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 1 and page_size 101
    Then the call should be rejected with a validation error about "page_size"

  Scenario: Sidnummer noll avvisas
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 0 and page_size 5
    Then the call should be rejected with a validation error about "page"

  Scenario: En sida förbi slutet ger en tom lista i stället för det äldsta brevet
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 99 and page_size 5
    Then the result should have an empty message list
    And has_more should be false
    And total should be 12 and pages 3
