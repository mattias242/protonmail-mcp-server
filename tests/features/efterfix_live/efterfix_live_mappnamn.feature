Feature: Begripligt fel när ett mapp- eller etikettnamn redan används
  Som en MCP-klient
  vill jag få veta varför create_folder misslyckas när namnet är upptaget
  eftersom Proton kräver unika namn över mappar och etiketter tillsammans.

  Scenario: En mapp med samma namn som en befintlig etikett
    Given the label "Labels/Kvitton" exists
    And Bridge refuses CREATE with Proton's error for a name in use
    When I create "Folders/Kvitton"
    Then the error should explain in Swedish that the name is already used by "Labels/Kvitton"
