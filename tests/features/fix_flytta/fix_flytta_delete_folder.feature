Feature: Delete a folder or label
  As an MCP client
  I do not want to be able to delete a folder with email in it by mistake,
  since Bridge deletes it anyway and a label then disappears from all emails.

  Scenario: An empty folder is deleted
    Given the folder "Folders/Gammalt" exists and is empty
    When I delete the folder "Folders/Gammalt"
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/Gammalt"

  Scenario: A folder with email is not deleted
    Given the email with UID "3" is in "Folders/Projekt"
    When I delete the folder "Folders/Projekt"
    Then the tool should give an error that mentions "inte tom"
    And Bridge should not have received any write command

  Scenario: A label with email is deleted when I explicitly ask for it
    Given the email with UID "3" is in "Labels/Kvitton"
    When I delete the folder "Labels/Kvitton" with force
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Labels/Kvitton"

  Scenario: A folder that does not exist gives a clear error
    When I delete the folder "Folders/Finns-inte"
    Then the tool should give an error that mentions "Folders/Finns-inte"
    And Bridge should not have received any write command
