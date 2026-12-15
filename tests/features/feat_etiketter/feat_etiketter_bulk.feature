Feature: Hantera flera mejl i ett anrop
  Som en MCP-klient
  vill jag kunna markera, flytta, radera och etikettera upp till 100 mejl i ett anrop
  och få veta för varje mejl om det lyckades.

  Scenario: Flera mejl markeras som lästa med ett enda kommando
    Given the emails with UID "1, 5, 9" are in "INBOX"
    When I mark the UID list "1, 5, 9" in "INBOX" as read
    Then the result should have ok "1, 5, 9" and no failures
    And Bridge should have received "UID STORE" with "1,5,9 +FLAGS (\Seen)"

  Scenario: Ett UID som saknas rapporteras utan att stoppa de andra
    Given the emails with UID "1, 5" are in "INBOX"
    When I mark the UID list "1, 5, 9" in "INBOX" as read
    Then the result should have ok "1, 5" and UID "9" failed with "Inget meddelande med UID 9 i INBOX"
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Seen)"

  Scenario: Flera mejl flyttas med UID MOVE i ett kommando
    Given the emails with UID "1, 5" are in "INBOX"
    When I move the UID list "1, 5" from "INBOX" to "Archive"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID MOVE" with "1,5 "Archive""
    And Bridge should not have received "EXPUNGE"

  Scenario: Säkerhetsvakterna gäller också för listor
    Given the emails with UID "1, 5" are in "Starred"
    When I move the UID list "1, 5" from "Starred" to "Trash"
    Then the tool should give an error that mentions "redan ligga i Trash"
    And Bridge should not have received any write command

  Scenario: Flera mejl tas bort till papperskorgen
    Given the emails with UID "1, 5" are in "INBOX"
    When I delete the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID MOVE" with "1,5 "Trash""

  Scenario: Permanent radering av flera mejl rör bara de angivna UID:na
    Given the emails with UID "1, 5, 6" are in "Trash"
    When I delete the UID list "1, 5" in "Trash" permanently
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "1,5"
    And Bridge should not have received "EXPUNGE"

  Scenario: Flera mejl får en etikett i ett kommando
    Given the label "Labels/Kvitton" exists
    And the emails with UID "1, 5" are in "INBOX"
    When I add the label "Kvitton" to the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID COPY" with "1,5 "Labels/Kvitton""

  Scenario: Etiketten tas bort från flera mejl och den som saknar etiketten rapporteras
    Given the label "Labels/Kvitton" exists
    And the email with UID "1" and Message-ID "<a@x>" is in "INBOX"
    And the email with Message-ID "<a@x>" has the label "Labels/Kvitton" with UID "11"
    And the email with UID "5" and Message-ID "<b@x>" is in "INBOX"
    When I remove the label "Kvitton" from the UID list "1, 5" in "INBOX"
    Then the result should have ok "1" and UID "5" failed with "har inte etiketten Labels/Kvitton"
    And Bridge should have received "UID EXPUNGE" with "11"

  Scenario: Flera mejl stjärnmärks
    Given the emails with UID "1, 5" are in "INBOX"
    When I star the UID list "1, 5" in "INBOX"
    Then the result should have ok "1, 5" and no failures
    And Bridge should have received "UID STORE" with "1,5 +FLAGS (\Flagged)"

  Scenario: Fler än 100 UID:n avvisas innan Bridge kontaktas
    When I mark 101 UIDs in "INBOX" as read
    Then the tool should give an error that mentions "högst 100"
    And Bridge should not have received any command

  Scenario: Ett ogiltigt UID i listan avvisar hela anropet innan Bridge kontaktas
    When I mark the UID list "1, 5:9" in "INBOX" as read
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command
