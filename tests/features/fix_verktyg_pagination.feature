Feature: Paging of the email list
  As an MCP client
  I want list_emails to reject unreasonable page parameters and never repeat emails
  so that I can page through a mailbox without duplicates or cryptic errors.

  Scenario: A page size of zero is rejected with a clear validation error
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 1 and page_size 0
    Then the call should be rejected with a validation error about "page_size"
    And no IMAP fetch should have been made

  Scenario: A page size over the cap is rejected
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 1 and page_size 101
    Then the call should be rejected with a validation error about "page_size"

  Scenario: A page number of zero is rejected
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 0 and page_size 5
    Then the call should be rejected with a validation error about "page"

  Scenario: A page past the end gives an empty list instead of the oldest email
    Given the mailbox INBOX contains 12 messages
    When I call list_emails with page 99 and page_size 5
    Then the result should have an empty message list
    And has_more should be false
    And total should be 12 and pages 3
