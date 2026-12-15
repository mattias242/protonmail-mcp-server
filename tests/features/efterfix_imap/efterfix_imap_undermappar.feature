Feature: En mapp med undermappar tas inte bort av misstag
  Som en MCP-klient
  vill jag inte kunna ta bort en tom mapp vars undermappar innehåller mejl utan force,
  eftersom Bridge tar bort mappen utan att titta på undermapparna.

  Scenario: En tom mapp med en undermapp som har mejl tas inte bort
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/A/B"
    When I delete the folder "Folders/A"
    Then the tool should give an error that mentions "Folders/A/B"
    And Bridge should not have received any write command

  Scenario: En tom mapp med en tom undermapp tas inte heller bort
    Given the folder "Folders/A" exists and is empty
    And the folder "Folders/A/B" exists and is empty
    When I delete the folder "Folders/A"
    Then the tool should give an error that mentions "undermapp"
    And Bridge should not have received any write command

  Scenario: Med force tas mappen bort trots undermappar
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/A/B"
    When I delete the folder "Folders/A" with force
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/A"

  Scenario: En mapp med liknande namn räknas inte som undermapp
    Given the folder "Folders/A" exists and is empty
    And the email with UID "3" is in "Folders/AB"
    And the email with UID "4" is in "Folders/A B/C"
    When I delete the folder "Folders/A"
    Then the tool should answer that it succeeded
    And Bridge should have received "LIST" with "Folders/A/*"
