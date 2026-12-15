Feature: An email that is already in the Trash is never deleted permanently by mistake
  As an MCP client
  I want delete_email and move_email to Trash to leave an email untouched when it is already in Trash,
  since Bridge otherwise deletes it permanently. An email to yourself is ONE Proton email that shows in both
  INBOX and Sent, and Bridge's Sent view shows it for 20–40 s after it has been moved to Trash.

  Scenario: The Sent copy of an email to yourself is deleted shortly after the INBOX copy
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    When I delete the email with UID "10" in "INBOX"
    And I delete the email with UID "20" in "Sent"
    Then the tool should answer that UID "20" succeeded with the explanation "ligger redan i papperskorgen"
    And the email "<sjalv@x>" should still be in "Trash"
    And Bridge should not have received any move from "Sent"

  Scenario: A bulk deletion where one of the emails is already in the Trash
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    And the email "<annat@x>" is in "Sent" with UID "21"
    When I delete the email with UID "10" in "INBOX"
    And I delete the UID list "20, 21" in "Sent"
    Then the bulk response should have UID "20, 21" as successful and an explanation that mentions UID "20"
    And the email "<sjalv@x>" should still be in "Trash"
    And the email "<annat@x>" should be in "Trash"
    And Bridge should have received exactly one search in "Trash"

  Scenario: move_email to Trash of an email that is already there
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    When I delete the email with UID "10" in "INBOX"
    And I move the email with UID "20" in "Sent" to "Trash"
    Then the tool should answer that UID "20" succeeded with the explanation "ligger redan i papperskorgen"
    And the email "<sjalv@x>" should still be in "Trash"

  Scenario: An ordinary email is moved to the Trash as before
    Given the email "<annat@x>" is in "Sent" with UID "21"
    When I delete the email with UID "21" in "Sent"
    Then the tool should answer True
    And the email "<annat@x>" should be in "Trash"

  Scenario: An email without a Message-ID is moved as before
    Given an email without Message-ID is in "INBOX" with UID "30"
    When I delete the email with UID "30" in "INBOX"
    Then the tool should answer True
    And Bridge should not have searched in "Trash"
