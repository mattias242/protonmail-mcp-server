Feature: get_email_headers uses the same keys as get_email
  As an MCP client
  I want to read message_id and reply_to with the same names in both tools
  since the tool description promises those names and a wrong name gives an empty value.

  Scenario: Headers with hyphens are returned with underscores
    Given the email with UID "7" in "Archive" has Message-ID "<abc@ex.se>" and Reply-To "svar@ex.se"
    When I fetch the headers for the email with UID "7" in "Archive"
    Then the response should have message_id "<abc@ex.se>"
    And the response should have reply_to "svar@ex.se"
    And no keys in the response should contain hyphens
