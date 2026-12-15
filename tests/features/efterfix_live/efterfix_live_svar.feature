Feature: Replying to an email to yourself
  As an MCP client
  I want to be able to reply to an email I sent to myself
  so that the reply reaches me instead of the tool saying that recipients are missing.

  Scenario: Reply to an email from your own account to your own account
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "me@proton.me"
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "me@proton.me"
    And the reply should have the subject "Re: Påminnelse"

  Scenario: Reply draft for an email to yourself
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "me@proton.me"
    When I create a reply draft to UID "3" in "INBOX"
    Then the draft should have the recipient "me@proton.me"

  Scenario: Your own email to someone else still goes to that recipient
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "anna@example.com"
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "anna@example.com"
