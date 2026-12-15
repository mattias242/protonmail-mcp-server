Feature: remove_label och add_label ger rätt svar per UID i svåra fall
  Som en MCP-klient
  vill jag att etikettverktygen rapporterar exakt vilka mejl som ändrades
  så att jag inte gör om eller missar något.

  Scenario: Bridge hinner ta bort etiketten från några mejl innan UID EXPUNGE nekas
    Given the label "Labels/Kvitton" exists
    And the email with UID "41" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    And the email with UID "42" and Message-ID "<b@x>" is in "INBOX"
    And the email with Message-ID "<b@x>" has the label "Labels/Kvitton" with UID "8"
    And Bridge removes the label from UID "7" but then refuses UID EXPUNGE with "backend error"
    When I remove the label "Kvitton" from the UID list "41, 42" in "INBOX"
    Then the result should have ok "41" and UID "42" failed with "backend error"
    And the email with Message-ID "<a@x>" should not be in "Labels/Kvitton"
    And the email with Message-ID "<b@x>" should be in "Labels/Kvitton"
    And Bridge should have received "UID STORE" with "8 -FLAGS (\Deleted)"

  Scenario: Ett vikt Message-ID med kommentar stoppar inte massborttagningen
    Given the label "Labels/Kvitton" exists
    And the email with UID "41" has the folded Message-ID "<c@x>" with the comment "(kommentar)" in "INBOX" and in "Labels/Kvitton" with UID "9"
    And the email with UID "42" and Message-ID "<b@x>" is in "INBOX"
    And the email with Message-ID "<b@x>" has the label "Labels/Kvitton" with UID "8"
    When I remove the label "Kvitton" from the UID list "41, 42" in "INBOX"
    Then the result should have ok "41, 42" and no failures

  Scenario: Ett mejl vars Message-ID inte går att söka på ger fel bara för det UID:t
    Given the label "Labels/Kvitton" exists
    And the email with UID "41" has the empty Message-ID "   " in "INBOX"
    And the email with UID "42" and Message-ID "<b@x>" is in "INBOX"
    And the email with Message-ID "<b@x>" has the label "Labels/Kvitton" with UID "8"
    When I remove the label "Kvitton" from the UID list "41, 42" in "INBOX"
    Then the result should have ok "42" and UID "41" failed with "saknar Message-ID"

  Scenario: En etikett som finns med annan versal används i stället för att en dubblett föreslås
    Given the label "Labels/Faktura" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "faktura" to UID "42" in "INBOX" with the follow-up fix step
    Then the tool should answer that it succeeded
    And the email with Message-ID "<a@x>" should be in "Labels/Faktura"
    And Bridge should not have received "CREATE"

  Scenario: remove_label hittar också etiketten med annan versal
    Given the label "Labels/Faktura" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Faktura" with UID "7"
    When I remove the label "FAKTURA" from the UID list "42" in "INBOX"
    Then the result should have ok "42" and no failures
    And the email with Message-ID "<a@x>" should not be in "Labels/Faktura"

  Scenario: Flera etiketter med annan versal ger fel som nämner dem, utan råd om att skapa en ny
    Given the label "Labels/Faktura" exists
    And the label "Labels/FAKTURA" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "faktura" to UID "42" in "INBOX" with the follow-up fix step
    Then the tool should give an error that mentions "Labels/Faktura"
    And the error should not mention "create_folder"
    And Bridge should not have received any write command

  Scenario: Bara remove_label säger att UID:n som saknar etiketten hamnar i failed
    Then the description of "remove_label" should mention "som saknar etiketten"
    And the description of "add_label" should not mention "som saknar etiketten"
    And the description of "flag_email" should not mention "som saknar etiketten"
    And the description of "unflag_email" should not mention "som saknar etiketten"
