Feature: Skapa och byta namn på mappar och etiketter
  Som en MCP-klient
  vill jag få veta direkt varför ett mappnamn inte fungerar hos Proton
  i stället för ett tyst "false" från Bridge.

  Scenario: Skapa en mapp under Folders
    When I create the folder "Folders/Projekt"
    Then the tool should answer that it succeeded
    And Bridge should have received "CREATE" with "Folders/Projekt"

  Scenario: Skapa en etikett under Labels
    When I create the folder "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "CREATE" with "Labels/Kvitton"

  Scenario: Namn utan Folders/ eller Labels/ avvisas med en förklaring
    When I create the folder "Projekt"
    Then the tool should give an error that mentions "Folders/"
    And Bridge should not have received any write command

  Scenario: Underetiketter finns inte i Proton
    When I create the folder "Labels/Jobb/Kunder"
    Then the tool should give an error that mentions "Underetiketter"
    And Bridge should not have received any write command

  Scenario: En mapp kan inte döpas om till en etikett
    When I rename "Folders/Projekt" to "Labels/Projekt"
    Then the tool should give an error that mentions "mellan mapp och etikett"
    And Bridge should not have received any write command

  Scenario: Systemmappar kan inte döpas om
    When I rename "INBOX" to "Folders/Inkorg"
    Then the tool should give an error that mentions "Folders/"
    And Bridge should not have received any write command

  Scenario: Om Bridge nekar får klienten veta varför
    Given Bridge refuses CREATE with "parent folder does not exist"
    When I create the folder "Folders/A/B"
    Then the tool should give an error that mentions "parent folder does not exist"
