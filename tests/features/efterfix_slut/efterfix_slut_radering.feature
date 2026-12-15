Feature: Permanent radering räknas som klar först när mejlet är borta ur All Mail
  Som en MCP-klient
  vill jag att delete_email(permanent=True) bara svarar "raderat" för mejl som verkligen är raderade,
  eftersom Bridge vid Code=2501 avbryter hela omgången före raderingen och då lämnar
  vanliga mejl kvar i All Mail utan mapp, osynliga i alla andra mappar.

  Scenario: Ett vanligt mejl i samma omgång som ett redan raderat mejl raderas på riktigt
    Given the email "<gone@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<gone@x>" is already deleted in Proton but still shows in Bridge
    And the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the UID list "5, 6" in "Trash" permanently
    Then the tool should answer that UID "5, 6" succeeded
    And the email "<keep@x>" should not be in any view, not even All Mail
    And the email "<gone@x>" should not be in any view, not even All Mail
    And Bridge should never have received EXPUNGE without a UID

  Scenario: Ett ensamt vanligt mejl som blev kvar i All Mail raderas via Trash
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the email with UID "6" in "Trash" permanently
    Then the tool should answer that it succeeded
    And the email "<keep@x>" should not be in any view, not even All Mail

  Scenario: Går det inte att kontrollera All Mail blir det ett fel i stället för "raderat"
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    And Bridge refuses searches
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
    And the email "<keep@x>" should only be in "All Mail"

  Scenario: Flera likadana mejl i All Mail gör att raderingen inte kan bekräftas
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And another email "tvillingen" with the same Message-ID "<keep@x>", time and size is in "Archive" with UID "3"
    And the email "tvillingen" also shows in "All Mail" with UID "52"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
    And the email "tvillingen" should only be in "Archive, All Mail"
