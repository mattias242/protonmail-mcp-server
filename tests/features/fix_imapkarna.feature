Feature: Robust IMAP-anslutning mot ProtonMail Bridge
  Som användare av MCP-servern
  vill jag att mejlverktygen alltid arbetar i rätt mapp och återhämtar sig från anslutningsfel
  så att jag aldrig ändrar fel meddelande och aldrig behöver starta om servern.

  Scenario: Radering i en felstavad mapp rör inte meddelandet i den förra mappen
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And a Bridge with the mailbox "Trash" that contains 0 messages
    And I have just listed the emails in "INBOX"
    When I delete message 1 in the mailbox "Inkorgen-felstavad"
    Then I should get an error saying that the mailbox "Inkorgen-felstavad" does not exist
    And Bridge should not have received any write command
    And a new listing of "INBOX" should show 2 messages

  Scenario: Sökning i en mapp som inte finns ger fel i stället för träffar från förra mappen
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    When I search in the mailbox "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: Listning av en mapp som inte finns ger fel i stället för en tom mapp
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    When I list the emails in "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: En nekad inloggning låser inte klienten
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge refuses the login
    When I list the emails in "INBOX"
    Then I should get an error saying that the login failed
    When Bridge accepts the login again
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: En inloggning som aldrig besvaras låser inte klienten
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge does not answer the login
    When I list the emails in "INBOX"
    Then I should get a timeout error
    When Bridge answers the login again
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: Ett anrop som avbryts mitt i inloggningen låser inte klienten
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge answers the login only after a while
    When the call is cancelled during the login
    And Bridge has had time to answer the login
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: En flytt som Bridge aldrig besvarar låser inte servern
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And a Bridge with the mailbox "Archive" that contains 0 messages
    And Bridge never answers "UID MOVE"
    When I move message 1 from "INBOX" to "Archive"
    Then I should get a timeout error
    When I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: Återanslutning lämnar inga gamla anslutningar öppna
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    And Bridge never answers "NOOP"
    When I list the emails in "INBOX" 3 times
    Then the listing should show 2 messages
    And Bridge should have at most 1 open connection

  Scenario: Bridge som inte körs ger ett tydligt fel direkt
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge is not running
    When I list the emails in "INBOX"
    Then I should get an error saying that Bridge cannot be reached
    And the call should have taken under 150 ms

  Scenario: Efter en omstart av Bridge återansluter nästa anrop direkt
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    When Bridge is restarted
    And I list the emails in "INBOX"
    Then the listing should show 2 messages
    And the call should have taken under 150 ms

  Scenario: Status för en mapp som inte finns ger fel i stället för en tom status
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    When I ask for the status of the mailbox "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: En sökning som Bridge avvisar ger fel i stället för inga träffar
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge rejects the search
    When I search in the mailbox "INBOX"
    Then I should get an error saying that the search failed
