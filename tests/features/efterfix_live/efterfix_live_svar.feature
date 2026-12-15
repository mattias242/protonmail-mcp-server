Feature: Svar på ett mejl till sig själv
  Som en MCP-klient
  vill jag kunna svara på ett mejl som jag skickat till mig själv
  så att svaret hamnar hos mig i stället för att verktyget säger att mottagare saknas.

  Scenario: Svar på ett mejl från det egna kontot till det egna kontot
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "me@proton.me"
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "me@proton.me"
    And the reply should have the subject "Re: Påminnelse"

  Scenario: Svarsutkast på ett mejl till sig själv
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "me@proton.me"
    When I create a reply draft to UID "3" in "INBOX"
    Then the draft should have the recipient "me@proton.me"

  Scenario: Eget mejl till någon annan går fortfarande till den mottagaren
    Given the email with UID "3" in "INBOX" is from "me@proton.me" to "anna@example.com"
    When I reply to UID "3" in "INBOX"
    Then the reply should be sent to "anna@example.com"
