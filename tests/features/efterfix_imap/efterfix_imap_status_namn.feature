Feature: Antalet mejl läses ur STATUS-svaret, inte ur mappnamnet
  Som en MCP-klient
  vill jag att skyddet mot att ta bort en mapp med mejl gäller oavsett vad mappen heter,
  eftersom Bridge skriver mappnamnet på samma rad som antalet.

  Scenario: En mapp som heter "Messages 0" och har mejl tas inte bort
    Given the email with UID "3" is in "Folders/Messages 0"
    And the email with UID "4" is in "Folders/Messages 0"
    When I delete the folder "Folders/Messages 0"
    Then the tool should give an error that mentions "inte tom (2 mejl)"
    And Bridge should not have received any write command

  Scenario: En tom mapp som heter "Messages 2024" tas bort
    Given the folder "Folders/Messages 2024" exists and is empty
    When I delete the folder "Folders/Messages 2024"
    Then the tool should answer that it succeeded
    And Bridge should have received "DELETE" with "Folders/Messages 2024"

  Scenario: Status för en mapp vars namn liknar ett STATUS-svar
    Given the email with UID "3" is in "Folders/x (MESSAGES 9 UNSEEN 9)"
    When I fetch the status of "Folders/x (MESSAGES 9 UNSEEN 9)"
    Then the status should be 1 emails and 0 unread
