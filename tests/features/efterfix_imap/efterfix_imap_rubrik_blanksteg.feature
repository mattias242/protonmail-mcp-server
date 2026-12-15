Feature: Långa blankteckenföljder i rubriker låser inte servern
  Som användare av MCP-servern
  vill jag att ett mejl med en extremt lång rubrik inte kan låsa servern,
  eftersom alla andra anrop väntar medan rubrikerna tolkas.

  Scenario: Ett ämne med 30 000 blanksteg mitt i tolkas snabbt
    Given the email with UID "7" in "INBOX" has a subject with 30000 spaces in the middle
    When I fetch the headers for UID "7" in "INBOX"
    Then the response should come within 1 second
