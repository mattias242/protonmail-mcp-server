Feature: Search hits have recipients and a Message-ID
  As an MCP client
  I want the search hits to have the same metadata as list_emails,
  since an empty "to" and "message_id" look like real values.

  Scenario: A search hit shows recipients and the Message-ID
    Given the email with UID "5" in "INBOX" is sent to "anna@example.se" with Message-ID "<abc@example.se>"
    When I search for unread messages in "INBOX"
    Then the hit with UID "5" should have to "anna@example.se" and message_id "<abc@example.se>"
