Feature: The string "null" as HTML text
  As an MCP client
  I want an HTML text that happens to be "null" to be sent as text
  so that the content does not silently disappear.

  Scenario: send_email with the HTML text "null"
    Given an MCP client with a stand-in for SMTP
    When I call the tool send_email with the HTML text "null"
    Then the SMTP client should get the HTML text "null"

  Scenario: reply_to_email with the HTML text "null"
    Given an MCP client with a stand-in for SMTP
    When I call the tool reply_to_email with the HTML text "null"
    Then the SMTP client's HTML text should start with "null"
