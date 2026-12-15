Feature: Servern märker när nya mejl kommer
  Som modell som hjälper användaren med mejlen
  vill jag få veta när ett nytt mejl kommer in utan att fråga Bridge om och om igen
  så att jag kan reagera direkt, utan att något markeras som läst.

  Bevakningen kör IMAP IDLE i egna anslutningar, en per mapp, aldrig i den
  delade anslutningen som verktygen använder. Bridge kopplar ner en IDLE som
  varat i 29 minuter, så den förnyas före det.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: Ett nytt mejl ger en händelse till lyssnarna
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    And the event queue for INBOX should contain UID 4

  Scenario: Mejl som fanns när bevakningen startade räknas inte som nya
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should only have got UID 4

  Scenario: Nya mejl markeras inte som lästa
    Given watching INBOX has started
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    And Bridge should only have received fetches with BODY.PEEK
    And the email with UID 4 should still be unread

  Scenario: Bevakningen använder inte verktygens delade anslutning
    Given watching INBOX has started
    Then the watcher should have its own connection to Bridge
    And the tools' shared connection should not have been used

  Scenario: IDLE förnyas innan Bridge kopplar ner den
    Given watching INBOX has started with renewal every 0.2 second
    When 0.9 seconds have passed
    Then Bridge should have received at least 3 IDLE on the same connection
    And the watcher should still watch INBOX

  Scenario: Bevakningen återansluter när Bridge startas om och missar inga mejl
    Given watching INBOX has started
    When Bridge is restarted and an email with the subject "Under avbrottet" arrives meanwhile
    Then the watcher should have reconnected
    And the listener should have got the email with UID 4 in INBOX with the subject "Under avbrottet"

  Scenario: Väntetiden mellan försöken fördubblas upp till taket
    Given a Bridge that cannot be reached
    When watching INBOX is started with the wait 1 second and the cap 4 seconds
    Then the waits between the attempts should start with 1, 2, 4, 4 seconds

  Scenario: Nytt UIDVALIDITY nollställer vattenmärket
    Given watching INBOX has started
    When Bridge changes UIDVALIDITY for INBOX and renumbers the emails to 1 and 2
    And Bridge is restarted
    Then the watcher should have reconnected
    When an email with the subject "Efter bytet" arrives in INBOX
    Then the listener should have got the email with UID 3 in INBOX with the subject "Efter bytet"

  Scenario: Uppstarten väntar inte på en Bridge som är nere
    Given a Bridge that cannot be reached
    When watching INBOX is started
    Then start should have returned at once
    And the watcher should not watch INBOX right now

  Scenario: Avstängd bevakning ansluter inte alls
    When the watcher is started with PROTONMAIL_WATCH_ENABLED=false
    Then Bridge should not have received any connection

  Scenario: stop städar alla bakgrundsuppgifter och anslutningar
    Given INBOX and "Folders/Kunder" are watched
    When the watcher is stopped
    Then no watcher tasks should remain
    And Bridge should have no open connections

  Scenario: En lyssnare som kraschar stoppar inte bevakningen
    Given watching INBOX has started with a listener that raises an error
    When an email with the subject "Offert" arrives in INBOX
    Then the listener should have got the email with UID 4 in INBOX with the subject "Offert"
    When an email with the subject "Nästa" arrives in INBOX
    Then the listener should have got the email with UID 5 in INBOX with the subject "Nästa"
