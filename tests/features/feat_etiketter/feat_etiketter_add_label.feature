Feature: Lägga till en etikett på ett mejl
  Som en MCP-klient
  vill jag kunna sätta en etikett på ett mejl
  utan att mejlet flyttas ur mappen där det ligger.

  Scenario: Etiketten läggs till med UID COPY och mejlet ligger kvar i Inkorgen
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Kvitton" to UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID COPY" with "42 "Labels/Kvitton""
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And the email with Message-ID "<a@x>" should be in "Labels/Kvitton"
    And Bridge should not have received "UID MOVE"

  Scenario: Etikettnamnet får anges med prefixet Labels/
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Labels/Kvitton" to UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID COPY" with "42 "Labels/Kvitton""

  Scenario: En etikett som inte finns ger fel som hänvisar till create_folder
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Saknas" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "create_folder("Labels/Saknas")"
    And Bridge should not have received any write command

  Scenario: Ett UID som inte finns i mappen ger fel i stället för "lyckades"
    Given the label "Labels/Kvitton" exists
    When I add the label "Kvitton" to UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Starred är ingen etikett utan stjärnmärkning
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Starred" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any write command

  Scenario: En mapp är ingen etikett
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I add the label "Folders/Projekt" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "move_email"
    And Bridge should not have received any write command

  Scenario: Om Bridge nekar får klienten veta varför
    Given the label "Labels/Kvitton" exists
    And the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    And Bridge refuses COPY with "backend error"
    When I add the label "Kvitton" to UID "42" in "INBOX"
    Then the tool should give an error that mentions "backend error"
