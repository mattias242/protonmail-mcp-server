Feature: Hämta ett meddelande med UID
  Som en MCP-klient
  vill jag hämta ett fullständigt meddelande via dess UID
  för att läsa innehållet i ett specifikt mail.

  Scenario: Hämta meddelande med giltigt UID
    Given I am connected to the IMAP server
    And a message with UID "456" exists in INBOX
    When I call get_email with uid "456"
    Then the result should contain the subject line "Test subject"
    And the result should contain the sender "sender@example.com"
    And the result should contain the body "Hello world!"
