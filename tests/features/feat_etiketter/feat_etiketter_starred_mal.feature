Feature: A move to Starred points to flag_email
  As an MCP client
  I want to know which tool stars an email
  when I try to move an email to Starred.

  Scenario: A move of an email to Starred is rejected with a pointer to flag_email
    Given the emails with UID "3" are in "INBOX"
    When I move the email with UID "3" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any command

  Scenario: A move of several emails to Starred is rejected the same way
    Given the emails with UID "3, 4" are in "INBOX"
    When I move the UID list "3, 4" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any command
