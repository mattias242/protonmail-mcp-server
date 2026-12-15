Feature: Ett misslyckat följdsteg gör inte ett lyckat anrop till ett fel
  Som en MCP-klient
  vill jag att unflag_email och delete_email(permanent=True) redovisar vad som faktiskt
  hände när ett följdsteg hänger eller anslutningen bryts, i stället för att hela anropet
  ser misslyckat ut eller att det som redan är klart försvinner ur svaret.

  Scenario: En timeout när mejlet tas bort ur Starred gör inte avmarkeringen till ett fel
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    And Bridge does not answer searches in "Starred"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the response should have an explanation that mentions "Starred"
    And the email "<a@x>" should not be starred

  Scenario: En timeout i kontrollen i All Mail ger ett fel per mejl, inte ett fel för hela raderingen
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    And Bridge does not answer searches in "All Mail"
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
