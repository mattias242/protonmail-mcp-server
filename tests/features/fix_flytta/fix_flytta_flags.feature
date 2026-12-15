Feature: Markera mejl som läst eller oläst
  Som en MCP-klient
  vill jag få veta om markeringen faktiskt gjordes
  i stället för ett "lyckades" för ett mejl som inte finns.

  Scenario: Markera ett befintligt mejl som läst
    Given the email with UID "42" is in "INBOX"
    When I mark the email with UID "42" in "INBOX" as read
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 +FLAGS (\Seen)"

  Scenario: Ett UID som inte finns ger fel i stället för "lyckades"
    When I mark the email with UID "99999" in "INBOX" as read
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Om Bridge nekar markeringen får klienten veta varför
    Given the email with UID "42" is in "INBOX"
    And Bridge refuses STORE with "backend error"
    When I mark the email with UID "42" in "INBOX" as unread
    Then the tool should give an error that mentions "backend error"
