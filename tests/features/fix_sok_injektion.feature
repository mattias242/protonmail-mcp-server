Feature: Search values cannot smuggle in IMAP commands of their own
  As a user of a reading tool
  I want a search value never to be able to become an IMAP command of its own
  so that a prompt injection in an email cannot delete or change my mail.

  Scenario: A line break in the subject is rejected before anything is sent
    Given I am connected to a mailbox
    When I search with subject "x\r\nZZ1 EXPUNGE"
    Then the search should be rejected with an error that mentions "subject"
    And no command should have been sent to the server

  Scenario: A line break in the sender is rejected before anything is sent
    Given I am connected to a mailbox
    When I search with from_addr "a@b.se\nZZ1 DELETE INBOX"
    Then the search should be rejected with an error that mentions "from_addr"
    And no command should have been sent to the server

  Scenario: A date with an appended command is rejected
    Given I am connected to a mailbox
    When I search with since "01-Jan-2020\r\nZZ3 UID STORE 1:* +FLAGS (\Deleted)"
    Then the search should be rejected with an error that mentions "since"
    And no command should have been sent to the server

  Scenario: A date in an unknown format is rejected instead of giving an empty response
    Given I am connected to a mailbox
    When I search with before "2024/01/05"
    Then the search should be rejected with an error that mentions "YYYY-MM-DD"
    And no command should have been sent to the server

  Scenario: An ISO date is sent in IMAP format
    Given I am connected to a mailbox
    When I search with since "2024-01-15"
    Then the server should have received the search criterion "SINCE 15-Jan-2024"
