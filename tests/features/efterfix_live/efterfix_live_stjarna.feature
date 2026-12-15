Feature: Borttagen stjärna syns direkt i Starred
  Som en MCP-klient
  vill jag att ett mejl försvinner ur Starred när jag tar bort stjärnan
  även om Bridge hämtar ändringen från Proton först en knapp minut senare.

  Scenario: Avmarkering i INBOX tar bort mejlet ur Starred men inte ur INBOX
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should not be starred
    And the email "<a@x>" should only be in "INBOX"
    And Bridge should never have received EXPUNGE without a UID

  Scenario: Avmarkering med UID:t från Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "7" in "Starred"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should only be in "INBOX"

  Scenario: Andra stjärnmärkta mejl ligger kvar i Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    And the email "<b@x>" is starred with UID "2" in "INBOX" and UID "8" in Starred
    When I remove the star from the UID list "1" in "INBOX"
    Then the tool should answer that UID "1" succeeded
    And the email "<b@x>" should only be in "INBOX, Starred"
