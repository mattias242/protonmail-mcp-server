Feature: wait_for_new_email håller sin tidsgräns även när Bridge hänger
  Som modell som väntar på ett mejl med en tidsgräns
  vill jag få svar inom ungefär den tid jag angav
  så att ett Bridge som hänger sig inte låser mig, eller andra verktyg, i minuter.

  Utan bevakning frågar verktyget Bridge direkt. Varje steg (hälsning,
  SELECT, SEARCH) har IMAP-tidsgränsen, men väntan som helhet får inte gå
  mer än några sekunder över timeout_seconds.

  Scenario: Bridge hänger sig mitt i sökningen
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And watching is switched off and the IMAP time limit is 10 seconds
    And check_new_emails has been called for INBOX
    And Bridge hangs on "UID SEARCH"
    When I wait for new emails in INBOX for at most 1 seconds
    Then the call should have given an error that Bridge did not answer within 5 seconds
    And the tools' shared connection should be released
    When Bridge answers again
    And I call check_new_emails for INBOX
    Then the response should contain no emails

  Scenario: Bridge tar emot anslutningen men skickar aldrig någon hälsning
    Given a Bridge that accepts connections but never answers
    And watching is switched off and the IMAP time limit is 10 seconds
    When I wait for new emails in INBOX for at most 1 seconds
    Then the call should have given an error that Bridge did not answer within 5 seconds
    And the tools' shared connection should be released
