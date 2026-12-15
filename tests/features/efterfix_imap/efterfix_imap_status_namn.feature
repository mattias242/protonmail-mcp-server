Feature: The number of emails is read from the STATUS response, not from the mailbox name
  As an MCP client
  I want the protection against deleting a mailbox with email to apply whatever the mailbox is called,
  since Bridge writes the mailbox name on the same line as the count.

  Scenario: A mailbox called "Messages 0" that has email is not deleted
    Given the email with UID "3" is in "Folders/Messages 0"
    And the email with UID "4" is in "Folders/Messages 0"
    When I delete the folder "Folders/Messages 0"
    Then the tool should give an error that mentions "inte tom (2 mejl)"
    And Bridge should not have received any write command

  Scenario: An empty mailbox called "Messages 2024" is deleted
    Given the folder "Folders/Messages 2024" exists and is empty
    When I delete the folder "Folders/Messages 2024"
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/Messages 2024"

  Scenario: Status of a mailbox whose name looks like a STATUS response
    Given the email with UID "3" is in "Folders/x (MESSAGES 9 UNSEEN 9)"
    When I fetch the status of "Folders/x (MESSAGES 9 UNSEEN 9)"
    Then the status should be 1 emails and 0 unread
