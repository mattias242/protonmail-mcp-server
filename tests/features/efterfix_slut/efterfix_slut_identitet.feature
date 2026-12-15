Feature: Samma Proton-mejl känns igen på Protons eget mejl-id
  Som en MCP-klient
  vill jag att move_email, delete_email och remove_label bara räknar ett mejl som
  "samma mejl" när det verkligen är det (X-Pm-Internal-Id), eftersom två olika mejl
  kan ha samma Message-ID, tid och storlek, och att ett tvetydigt fall blir ett fel
  i stället för ett påstått lyckat resultat.

  Scenario: Ett annat mejl med samma Message-ID, tid och storlek i papperskorgen hindrar inte borttagningen
    Given the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "9"
    When I delete the UID list "1" in "INBOX"
    Then the tool should answer that UID "1" succeeded
    And the email "<a@x>" should only be in "Trash, All Mail"
    And the email "tvillingen" should only be in "Trash"

  Scenario: Samma Proton-mejl som redan ligger i papperskorgen lämnas orört
    Given the email "<a@x>" is in "Sent" with UID "1" and in All Mail with UID "50"
    And the same Proton email "<a@x>" also shows in "Trash" with UID "9"
    When I delete the email with UID "1" in "Sent"
    Then the tool should answer that it succeeded
    And the response should have an explanation that mentions "ligger redan i papperskorgen"
    And Bridge should not have received any write commands

  Scenario: Utan X-Pm-Internal-Id blir flera likadana mejl i målet ett fel, inte ett lyckat svar
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvilling 1" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "9"
    And another email "tvilling 2" with the same Message-ID "<a@x>", time and size is in "Trash" with UID "10"
    When I delete the UID list "1" in "INBOX"
    Then no UID should have succeeded
    And the tool should give an error that mentions "går inte att avgöra"
    And Bridge should not have received any write commands
    And the email "<a@x>" should only be in "INBOX, All Mail"

  Scenario: Etiketten tas bort från rätt mejl när en tvilling har samma etikett
    Given the email "<a@x>" is in "INBOX" with UID "1"
    And the same Proton email "<a@x>" also shows in "Labels/Kvitton" with UID "3"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is in "INBOX" with UID "2"
    And the email "tvillingen" also shows in "Labels/Kvitton" with UID "4"
    When I remove the label "Kvitton" from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should only be in "INBOX"
    And the email "tvillingen" should only be in "INBOX, Labels/Kvitton"
