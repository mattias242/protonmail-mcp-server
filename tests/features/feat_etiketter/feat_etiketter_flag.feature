Feature: Stjärnmärka mejl
  Som en MCP-klient
  vill jag kunna stjärnmärka och avmarkera mejl
  så att de syns under Starred i Proton.

  Scenario: Stjärnmärkning sätter \Flagged på just det mejlet
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I star UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 +FLAGS (\Flagged)"

  Scenario: Avmarkering tar bort \Flagged och mejlet ligger kvar
    Given the email with UID "42" and Message-ID "<a@x>" is in "INBOX"
    When I remove the star from UID "42" in "INBOX"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID STORE" with "42 -FLAGS (\Flagged)"
    And the email with Message-ID "<a@x>" should be in "INBOX"
    And Bridge should not have received "UID EXPUNGE"

  Scenario: Ett UID som inte finns ger fel i stället för "lyckades"
    When I star UID "99999" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command
