Feature: Strängen "null" som HTML-text
  Som en MCP-klient
  vill jag att en HTML-text som råkar vara "null" skickas som text
  så att innehållet inte tyst försvinner.

  Scenario: send_email med HTML-texten "null"
    Given an MCP client with a stand-in for SMTP
    When I call the tool send_email with the HTML text "null"
    Then the SMTP client should get the HTML text "null"

  Scenario: reply_to_email med HTML-texten "null"
    Given an MCP client with a stand-in for SMTP
    When I call the tool reply_to_email with the HTML text "null"
    Then the SMTP client's HTML text should start with "null"
