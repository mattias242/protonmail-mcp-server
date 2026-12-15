Feature: Create and rename folders and labels
  As an MCP client
  I want to know at once why a folder name does not work in Proton
  instead of a silent "false" from Bridge.

  Scenario: Create a folder under Folders
    When I create the folder "Folders/Projekt"
    Then the tool should answer that it succeeded
    And Bridge should have received "CREATE" with "Folders/Projekt"

  Scenario: Create a label under Labels
    When I create the folder "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "CREATE" with "Labels/Kvitton"

  Scenario: Names without Folders/ or Labels/ are rejected with an explanation
    When I create the folder "Projekt"
    Then the tool should give an error that mentions "Folders/"
    And Bridge should not have received any write command

  Scenario: Sublabels do not exist in Proton
    When I create the folder "Labels/Jobb/Kunder"
    Then the tool should give an error that mentions "Underetiketter"
    And Bridge should not have received any write command

  Scenario: A folder cannot be renamed to a label
    When I rename "Folders/Projekt" to "Labels/Projekt"
    Then the tool should give an error that mentions "mellan mapp och etikett"
    And Bridge should not have received any write command

  Scenario: System folders cannot be renamed
    When I rename "INBOX" to "Folders/Inkorg"
    Then the tool should give an error that mentions "Folders/"
    And Bridge should not have received any write command

  Scenario: If Bridge refuses, the client learns why
    Given Bridge refuses CREATE with "parent folder does not exist"
    When I create the folder "Folders/A/B"
    Then the tool should give an error that mentions "parent folder does not exist"
