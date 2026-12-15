Feature: Ett mejl räknas som mitt eget bara om det bevisligen skickats från kontot
  Som en MCP-klient
  vill jag att ett svar på ett mejl som bara påstår sig vara från mitt konto (förfalskad From)
  behandlas som ett vanligt mottaget mejl, så att svaret inte går till de adresser
  som förfalskaren skrev i To.

  Scenario: Ett förfalskat mejl "från mig" till en lookalike-adress
    Given my account is "me@proton.me"
    And the email with UID "3" in "INBOX" is from "me@proton.me" to "ekonomi@pr0ton-me.com" and marked "X-Pm-Origin: external"
    When I reply to UID "3" in "INBOX"
    Then the reply should not be sent to "ekonomi@pr0ton-me.com"
    And the reply should be sent to "me@proton.me"

  Scenario: Ett eget skickat mejl går till sin mottagare
    Given my account is "me@proton.me"
    And the email with UID "3" in "Sent" is from "me@proton.me" to "anna@example.com" and marked "X-Pm-Origin: internal"
    When I reply to UID "3" in "Sent"
    Then the reply should be sent to "anna@example.com"

  Scenario: Ett eget mejl utan märkning som finns i Sent går till sin mottagare
    Given my account is "me@proton.me"
    And the email with UID "3" in "INBOX" is from "me@proton.me" to "anna@example.com" and the same Proton email is in Sent
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "anna@example.com"
