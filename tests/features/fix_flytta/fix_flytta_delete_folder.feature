Feature: Ta bort en mapp eller etikett
  Som en MCP-klient
  vill jag inte kunna ta bort en mapp med mejl i av misstag,
  eftersom Bridge tar bort den ändå och en etikett då försvinner från alla mejl.

  Scenario: En tom mapp tas bort
    Given the folder "Folders/Gammalt" exists and is empty
    When I delete the folder "Folders/Gammalt"
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/Gammalt"

  Scenario: En mapp med mejl tas inte bort
    Given the email with UID "3" is in "Folders/Projekt"
    When I delete the folder "Folders/Projekt"
    Then the tool should give an error that mentions "inte tom"
    And Bridge should not have received any write command

  Scenario: En etikett med mejl tas bort när jag uttryckligen ber om det
    Given the email with UID "3" is in "Labels/Kvitton"
    When I delete the folder "Labels/Kvitton" with force
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Labels/Kvitton"

  Scenario: En mapp som inte finns ger ett tydligt fel
    When I delete the folder "Folders/Finns-inte"
    Then the tool should give an error that mentions "Folders/Finns-inte"
    And Bridge should not have received any write command
