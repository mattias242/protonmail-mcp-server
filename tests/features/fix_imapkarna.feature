Feature: A robust IMAP connection to ProtonMail Bridge
  As a user of the MCP server
  I want the email tools always to work in the right mailbox and recover from connection errors
  so that I never change the wrong message and never need to restart the server.

  Scenario: A deletion in a misspelled mailbox does not touch the message in the previous mailbox
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And a Bridge with the mailbox "Trash" that contains 0 messages
    And I have just listed the emails in "INBOX"
    When I delete message 1 in the mailbox "Inkorgen-felstavad"
    Then I should get an error saying that the mailbox "Inkorgen-felstavad" does not exist
    And Bridge should not have received any write command
    And a new listing of "INBOX" should show 2 messages

  Scenario: A search in a mailbox that does not exist gives an error instead of hits from the previous mailbox
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    When I search in the mailbox "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: Listing a mailbox that does not exist gives an error instead of an empty mailbox
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    When I list the emails in "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: A refused login does not lock the client
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge refuses the login
    When I list the emails in "INBOX"
    Then I should get an error saying that the login failed
    When Bridge accepts the login again
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: A login that is never answered does not lock the client
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge does not answer the login
    When I list the emails in "INBOX"
    Then I should get a timeout error
    When Bridge answers the login again
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: A call cancelled in the middle of the login does not lock the client
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge answers the login only after a while
    When the call is cancelled during the login
    And Bridge has had time to answer the login
    And I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: A move that Bridge never answers does not lock the server
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And a Bridge with the mailbox "Archive" that contains 0 messages
    And Bridge never answers "UID MOVE"
    When I move message 1 from "INBOX" to "Archive"
    Then I should get a timeout error
    When I list the emails in "INBOX"
    Then the listing should show 2 messages

  Scenario: Reconnecting leaves no old connections open
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    And Bridge never answers "NOOP"
    When I list the emails in "INBOX" 3 times
    Then the listing should show 2 messages
    And Bridge should have at most 1 open connection

  Scenario: A Bridge that is not running gives a clear error at once
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge is not running
    When I list the emails in "INBOX"
    Then I should get an error saying that Bridge cannot be reached
    And the call should have taken under 150 ms

  Scenario: After a restart of Bridge the next call reconnects at once
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And I have just listed the emails in "INBOX"
    When Bridge is restarted
    And I list the emails in "INBOX"
    Then the listing should show 2 messages
    And the call should have taken under 150 ms

  Scenario: Status of a mailbox that does not exist gives an error instead of an empty status
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    When I ask for the status of the mailbox "Finns-inte"
    Then I should get an error saying that the mailbox "Finns-inte" does not exist

  Scenario: A search that Bridge rejects gives an error instead of no hits
    Given a Bridge with the mailbox "INBOX" that contains 2 messages
    And Bridge rejects the search
    When I search in the mailbox "INBOX"
    Then I should get an error saying that the search failed
