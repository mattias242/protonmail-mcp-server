Feature: Inställningar för bevakning av nya mejl
  Som användare av MCP-servern
  vill jag kunna välja vilka mappar som bevakas och kunna stänga av bevakningen
  så att servern inte håller fler anslutningar till Bridge än jag vill.

  Varje bevakad mapp är en egen IMAP-anslutning till Bridge, därför finns ett tak.

  Scenario: Standard är att INBOX bevakas
    Given no watch settings are set
    Then watching should be switched on
    And the watched mailboxes should be "INBOX"

  Scenario: Flera mappar anges kommaseparerat
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX, Folders/Kunder ,Labels/Viktigt"
    Then the watched mailboxes should be "INBOX|Folders/Kunder|Labels/Viktigt"

  Scenario: Samma mapp två gånger bevakas en gång
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX,inbox,Folders/A,Folders/A"
    Then the watched mailboxes should be "INBOX|Folders/A"

  Scenario: Fler än fem mappar avvisas
    Given PROTONMAIL_WATCH_MAILBOXES is "A,B,C,D,E,F"
    Then the settings should be rejected with "högst 5"

  Scenario: En tom lista avvisas
    Given PROTONMAIL_WATCH_MAILBOXES is " , "
    Then the settings should be rejected with "PROTONMAIL_WATCH_ENABLED=false"

  Scenario: Ett mappnamn med kontrolltecken avvisas
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX,Folders/A\rB"
    Then the settings should be rejected with "Ogiltigt mappnamn"

  Scenario: Bevakningen kan stängas av
    Given PROTONMAIL_WATCH_ENABLED is "false"
    Then watching should be switched off
