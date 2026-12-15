Feature: Tydligt fel när ett brev inte finns
  Som en MCP-klient
  vill jag få ett felmeddelande som säger att brevet inte finns
  i stället för ett tomt svar som ser ut som att ingenting hände.

  Scenario: Hämta ett brev med ett UID som inte finns
    Given the mailbox "Archive" has no email with UID "999"
    When I call get_email with uid "999" in the mailbox "Archive"
    Then the call should fail with the message "Inget meddelande med UID 999 i Archive"

  Scenario: Hämta headers för ett UID som inte finns
    Given the mailbox "INBOX" has no email with UID "999"
    When I call get_email_headers with uid "999" in the mailbox "INBOX"
    Then the call should fail with the message "Inget meddelande med UID 999 i INBOX"
