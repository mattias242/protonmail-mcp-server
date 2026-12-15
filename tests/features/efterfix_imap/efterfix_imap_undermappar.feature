Feature: A mailbox with subfolders is not deleted by mistake
  As an MCP client
  I do not want to be able to delete an empty mailbox whose subfolders contain email without force,
  since Bridge deletes the mailbox without looking at the subfolders.

  Scenario: An empty mailbox with a subfolder that has email is not deleted
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/A/B"
    When I delete the folder "Folders/A"
    Then the tool should give an error that mentions "Folders/A/B"
    And Bridge should not have received any write command

  Scenario: An empty mailbox with an empty subfolder is not deleted either
    Given the folder "Folders/A" exists and is empty
    And the folder "Folders/A/B" exists and is empty
    When I delete the folder "Folders/A"
    Then the tool should give an error that mentions "undermapp"
    And Bridge should not have received any write command

  Scenario: With force the mailbox is deleted despite subfolders
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/A/B"
    When I delete the folder "Folders/A" with force
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/A"

  Scenario: A mailbox with a similar name does not count as a subfolder
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/AB"
    And the email with UID "4" is in "Folders/A B/C"
    When I delete the folder "Folders/A"
    Then the tool should answer that it succeeded
    And Bridge should have received "LIST" with "Folders/A/*"
