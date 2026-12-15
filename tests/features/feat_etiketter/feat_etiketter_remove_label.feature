Feature: Ta bort en etikett från ett mejl
  Som en MCP-klient
  vill jag kunna ta bort en etikett från ett mejl
  utan att mejlet flyttas, raderas eller förlorar andra etiketter.

  Scenario: Etiketten tas bort med UID EXPUNGE på mejlets UID i etiketten
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "7 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "7"
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And the email with Message-ID "<a@x>" should not be in "Labels/Kvitton"
    And Bridge should not have received "EXPUNGE"

  Scenario: Andra mejl i etiketten berörs inte, inte heller de med liknande Message-ID
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    And the email with UID "43" and Message-ID "<ba@x>" is in "INBOX"
    And the email with Message-ID "<ba@x>" has the label "Labels/Kvitton" with UID "8"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And the email with Message-ID "<ba@x>" should be in "Labels/Kvitton"
    And Bridge should not have received "UID EXPUNGE" with "8"

  Scenario: Ett mejl som inte har etiketten ger fel och inget ändras
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "har inte etiketten Labels/Kvitton"
    And Bridge should not have received any write command

  Scenario: Etiketten kan tas bort direkt i etikettens egen vy
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    When I remove the label "Kvitton" from UID "7" in "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID EXPUNGE" with "7"
    And the email with Message-ID "<a@x>" should be in "INBOX"

  Scenario: En etikett som inte finns ger fel som hänvisar till create_folder
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the label "Saknas" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "create_folder("Labels/Saknas")"
    And Bridge should not have received any write command

  Scenario: Ett UID som inte finns i mappen ger fel
    Given the label "Labels/Kvitton" exists
    When I remove the label "Kvitton" from UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Om Bridge nekar borttagningen lämnas ingen raderingsmarkering kvar
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "7"
    And Bridge refuses EXPUNGE with "backend error"
    When I remove the label "Kvitton" from UID "42" in "INBOX"
    Then the tool should give an error that mentions "backend error"
    And Bridge should have received "UID STORE" with "7 -FLAGS (\Deleted)"
