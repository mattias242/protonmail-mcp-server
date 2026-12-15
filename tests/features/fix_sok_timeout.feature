Feature: Konfigurerbar IMAP-timeout
  Som användare med ett stort konto
  vill jag kunna ge långsamma sökningar mer tid
  så att en SEARCH i All Mail inte avbryts efter 10 sekunder.

  Scenario: Standardtiden räcker för Bridges söktider
    Given no IMAP timeout is set
    When the settings are read
    Then the IMAP timeout should be 30 seconds

  Scenario: Timeouten kan höjas via miljövariabel
    Given PROTONMAIL_IMAP_TIMEOUT is "120"
    When the settings are read
    Then the IMAP timeout should be 120 seconds

  Scenario: IMAP-klienten använder den inställda timeouten
    Given PROTONMAIL_IMAP_TIMEOUT is "60"
    When the IMAP client is created
    Then the client's command timeout should be 60 seconds
    And the client's timeout for UID commands should be 60 seconds
