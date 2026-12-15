Feature: Settings for watching for new email
  As a user of the MCP server
  I want to be able to choose which mailboxes are watched and to switch the watcher off
  so that the server does not hold more connections to Bridge than I want.

  Every watched mailbox is an IMAP connection of its own to Bridge, so there is a cap.

  Scenario: By default INBOX is watched
    Given no watch settings are set
    Then watching should be switched on
    And the watched mailboxes should be "INBOX"

  Scenario: Several mailboxes are given comma-separated
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX, Folders/Kunder ,Labels/Viktigt"
    Then the watched mailboxes should be "INBOX|Folders/Kunder|Labels/Viktigt"

  Scenario: The same mailbox twice is watched once
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX,inbox,Folders/A,Folders/A"
    Then the watched mailboxes should be "INBOX|Folders/A"

  Scenario: More than five mailboxes are rejected
    Given PROTONMAIL_WATCH_MAILBOXES is "A,B,C,D,E,F"
    Then the settings should be rejected with "högst 5"

  Scenario: An empty list is rejected
    Given PROTONMAIL_WATCH_MAILBOXES is " , "
    Then the settings should be rejected with "PROTONMAIL_WATCH_ENABLED=false"

  Scenario: A mailbox name with control characters is rejected
    Given PROTONMAIL_WATCH_MAILBOXES is "INBOX,Folders/A\rB"
    Then the settings should be rejected with "Ogiltigt mappnamn"

  Scenario: The watcher can be switched off
    Given PROTONMAIL_WATCH_ENABLED is "false"
    Then watching should be switched off
