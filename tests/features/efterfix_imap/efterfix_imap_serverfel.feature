Feature: Serverfel vid listning och hämtning syns som fel
  Som en MCP-klient
  vill jag få veta när Bridge nekar en listning eller hämtning, med Bridges förklaring,
  så att jag inte tror att brevlådan är tom eller att ett mejl inte finns.

  Scenario: Bridge nekar LIST
    Given Bridge refuses LIST with "sync in progress"
    When I list the mailboxes
    Then the tool should give an error that mentions "sync in progress"

  Scenario: Bridge nekar FETCH när en sida listas
    Given the email with UID "3" is in "INBOX"
    And Bridge refuses FETCH with "backend unavailable"
    When I list the emails in "INBOX"
    Then the tool should give an error that mentions "backend unavailable"

  Scenario: Bridge nekar hämtningen av ett mejl som finns
    Given the email with UID "4" is in "INBOX"
    And Bridge refuses FETCH with "failed to build message"
    When I fetch the email with UID "4" in "INBOX"
    Then the tool should give an error that mentions "failed to build message"
    And the error should not claim that the email is missing

  Scenario: Bridge nekar hämtningen av rubrikerna
    Given the email with UID "4" is in "INBOX"
    And Bridge refuses FETCH with "failed to build message"
    When I fetch the headers for UID "4" in "INBOX"
    Then the tool should give an error that mentions "failed to build message"
    And the error should not claim that the email is missing

  Scenario: Ett UID som inte finns ger fortfarande "Inget meddelande"
    Given the email with UID "4" is in "INBOX"
    When I fetch the email with UID "5" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 5"
