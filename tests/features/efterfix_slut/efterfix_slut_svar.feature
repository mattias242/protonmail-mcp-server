Feature: An email counts as my own only if it was demonstrably sent from the account
  As an MCP client
  I want a reply to an email that only claims to be from my account (forged From)
  to be treated as an ordinary received email, so that the reply does not go to the addresses
  the forger wrote in To.

  Scenario: A forged email "from me" to a lookalike address
    Given my account is "me@proton.me"
    And the email with UID "3" in "INBOX" is from "me@proton.me" to "ekonomi@pr0ton-me.com" and marked "X-Pm-Origin: external"
    When I reply to UID "3" in "INBOX"
    Then the reply should not be sent to "ekonomi@pr0ton-me.com"
    And the reply should be sent to "me@proton.me"

  Scenario: An email I sent myself goes to its recipient
    Given my account is "me@proton.me"
    And the email with UID "3" in "Sent" is from "me@proton.me" to "anna@example.com" and marked "X-Pm-Origin: internal"
    When I reply to UID "3" in "Sent"
    Then the reply should be sent to "anna@example.com"

  Scenario: An email of my own without the marking that is in Sent goes to its recipient
    Given my account is "me@proton.me"
    And the email with UID "3" in "INBOX" is from "me@proton.me" to "anna@example.com" and the same Proton email is in Sent
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "anna@example.com"
