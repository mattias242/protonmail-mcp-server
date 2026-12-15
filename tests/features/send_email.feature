Feature: Send an email
  As an MCP client
  I want to be able to send email via SMTP
  to communicate with others.

  Scenario: Send a simple email
    Given I am connected to the SMTP server
    When I send an email to "bob@example.com" with subject "Hej" and body "Hejsan Bob"
    Then the email should have been sent successfully
    And the SMTP client should have been called with the right recipient "bob@example.com"
