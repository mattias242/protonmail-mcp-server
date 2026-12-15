Feature: An understandable error when a folder or label name is already in use
  As an MCP client
  I want to know why create_folder fails when the name is taken
  since Proton requires unique names across folders and labels together.

  Scenario: A folder with the same name as an existing label
    Given the label "Labels/Kvitton" exists
    And Bridge refuses CREATE with Proton's error for a name in use
    When I create "Folders/Kvitton"
    Then the error should explain in Swedish that the name is already used by "Labels/Kvitton"
