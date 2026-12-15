Feature: UID och mappnamn med dolda tecken avvisas
  Som användare av ett läsverktyg
  vill jag att ett UID eller mappnamn med en avslutande radbrytning eller
  siffror från andra skriftsystem avvisas,
  eftersom radbrytningen annars skickas rakt ut i IMAP-kommandot.

  Scenario: Ett UID med en avslutande radbrytning avvisas
    Given the email with UID "123" is in "INBOX"
    When I fetch the email with UID "123\n" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: Ett UID med siffror från ett annat skriftsystem avvisas
    When I fetch the email with UID "１２３" in "INBOX"
    Then the tool should give an error that mentions "Ogiltigt UID"
    And Bridge should not have received any command

  Scenario: Ett mappnamn med en avslutande radbrytning avvisas
    When I fetch the status of "INBOX\n"
    Then the tool should give an error that mentions "Ogiltigt mailbox-namn"
    And Bridge should not have received any command
