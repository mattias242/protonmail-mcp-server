Feature: Radera ett meddelande
  Som en MCP-klient
  vill jag kunna ta bort ett meddelande via dess UID
  för att rensa min brevlåda. Borttaget hamnar i papperskorgen (Trash).

  Scenario: Radera meddelande med giltigt UID
    Given I am connected to the IMAP server
    And message with UID "99" exists in INBOX
    When I call delete_email with uid "99"
    Then the deletion should have succeeded
    And the IMAP client should have called delete_message with UID "99" without permanent deletion
