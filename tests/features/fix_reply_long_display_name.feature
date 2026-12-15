Feature: A reply drops an unreasonably long display name but keeps the address
  As a user of an LLM that answers my email
  I want a reply to an email with a huge display name to be built quickly
  so that a sender cannot slow the server down with a display name made of thousands of comments,
  while the reply still goes to the right address.

  Scenario: A display name over 256 characters is dropped from the reply's To
    Given an email from "a@x.se" with a display name of 257 characters
    When I reply to the email
    Then the reply goes to "a@x.se"
    And the reply's To header is exactly "a@x.se"

  Scenario: A display name of 256 characters is kept
    Given an email from "a@x.se" with a display name of 256 characters
    When I reply to the email
    Then the reply goes to "a@x.se"
    And the reply's To header contains the display name

  Scenario: A display name made of thousands of comments is dropped
    Given an email from "a@x.se" followed by 16600 comments "(a)"
    When I reply to the email
    Then the reply goes to "a@x.se"
    And the reply's To header is exactly "a@x.se"
