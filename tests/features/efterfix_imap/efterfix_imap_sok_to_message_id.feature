Feature: Sökträffar har mottagare och Message-ID
  Som en MCP-klient
  vill jag att sökträffarna har samma metadata som list_emails,
  eftersom ett tomt "to" och "message_id" ser ut som riktiga värden.

  Scenario: En sökträff visar mottagare och Message-ID
    Given the email with UID "5" in "INBOX" is sent to "anna@example.se" with Message-ID "<abc@example.se>"
    When I search for unread messages in "INBOX"
    Then the hit with UID "5" should have to "anna@example.se" and message_id "<abc@example.se>"
