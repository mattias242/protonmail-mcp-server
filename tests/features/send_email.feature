Feature: Skicka ett mail
  Som en MCP-klient
  vill jag kunna skicka e-post via SMTP
  för att kommunicera med andra.

  Scenario: Skicka ett enkelt mail
    Given I am connected to the SMTP server
    When I send an email to "bob@example.com" with subject "Hej" and body "Hejsan Bob"
    Then the email should have been sent successfully
    And the SMTP client should have been called with the right recipient "bob@example.com"
