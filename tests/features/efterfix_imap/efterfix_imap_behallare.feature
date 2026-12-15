Feature: Behållare som Folders och Labels ger fel i stället för en tom mapp
  Som en MCP-klient
  vill jag få veta när jag frågar efter en behållare i stället för en mapp,
  eftersom Bridge svarar som om den vore en tom mapp.

  Scenario: Status för behållaren Folders
    Given Bridge shows "Folders" as a container
    When I fetch the status of "Folders"
    Then the tool should give an error that mentions "Folders är en behållare, inte en mapp"

  Scenario: Mejllistan för behållaren Labels
    Given Bridge shows "Labels" as a container
    When I list the emails in "Labels"
    Then the tool should give an error that mentions "Labels är en behållare, inte en mapp"

  Scenario: Sökning i en behållare
    Given Bridge shows "Folders" as a container
    When I search for unread messages in "Folders"
    Then the tool should give an error that mentions "är en behållare"

  Scenario: Ett mejl i en behållare
    Given Bridge shows "Labels" as a container
    When I fetch the email with UID "1" in "Labels"
    Then the tool should give an error that mentions "är en behållare"

  Scenario: En vanlig tom mapp är fortfarande bara tom
    Given Bridge shows "Folders" as a container
    And the folder "Folders/Tom" exists and is empty
    When I fetch the status of "Folders/Tom"
    Then the status should be 0 emails and 0 unread

  Scenario: En mapp med mejl kostar ingen extra listning
    Given the email with UID "3" is in "INBOX"
    When I list the emails in "INBOX"
    Then Bridge should not have received "LIST"
