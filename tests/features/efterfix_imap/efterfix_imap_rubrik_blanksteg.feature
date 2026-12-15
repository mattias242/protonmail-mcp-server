Feature: Long runs of whitespace in headers do not lock the server
  As a user of the MCP server
  I want an email with an extremely long header not to be able to lock the server,
  since all other calls wait while the headers are parsed.

  Scenario: A subject with 30,000 spaces in the middle is parsed quickly
    Given the email with UID "7" in "INBOX" has a subject with 30000 spaces in the middle
    When I fetch the headers for UID "7" in "INBOX"
    Then the response should come within 1 second
