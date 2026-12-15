Feature: Ta bort ett mejl till papperskorgen
  Som en MCP-klient
  vill jag att "ta bort" flyttar mejlet till papperskorgen som i Protons egna appar,
  och att permanent radering bara sker när jag uttryckligen ber om det.

  Scenario: Ta bort flyttar mejlet till Trash
    Given the email with UID "42" is in "INBOX"
    When I delete the email with UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Trash""
    And Bridge should not have received "EXPUNGE"
    And Bridge should not have received "UID EXPUNGE"

  Scenario: Ta bort ett mejl som redan ligger i Trash kräver uttrycklig permanent radering
    Given the email with UID "7" is in "Trash"
    When I delete the email with UID "7" in "Trash"
    Then the tool should give an error that mentions "permanent=True"
    And Bridge should not have received any write command

  Scenario: Permanent radering i Trash tar bara bort det mejlet
    Given the email with UID "7" is in "Trash"
    When I delete the email with UID "7" in "Trash" permanently
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "7 +FLAGS (\Deleted)"
    And Bridge should have received "UID EXPUNGE" with "7"
    And Bridge should not have received "EXPUNGE"

  Scenario: Permanent radering utanför Trash och Drafts avvisas
    Given the email with UID "42" is in "INBOX"
    When I delete the email with UID "42" in "INBOX" permanently
    Then the tool should give an error that mentions "bara i Trash"
    And Bridge should not have received any write command

  Scenario: Ta bort i All Mail avvisas med en begriplig förklaring
    Given the email with UID "7" is in "All Mail"
    When I delete the email with UID "7" in "All Mail"
    Then the tool should give an error that mentions "All Mail"
    And Bridge should not have received any write command

  Scenario: Ett UID som inte finns ger fel i stället för "lyckades"
    When I delete the email with UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Om den permanenta raderingen nekas tas borttagningsmarkeringen bort igen
    Given the email with UID "7" is in "Trash"
    And Bridge refuses EXPUNGE with "operation not allowed"
    When I delete the email with UID "7" in "Trash" permanently
    Then the tool should give an error that mentions "operation not allowed"
    And Bridge should have received "UID STORE" with "7 -FLAGS (\Deleted)"
