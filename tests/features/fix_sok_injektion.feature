Feature: Sökvärden kan inte smuggla in egna IMAP-kommandon
  Som användare av ett läsverktyg
  vill jag att ett sökvärde aldrig kan bli ett eget IMAP-kommando
  så att en prompt-injektion i ett mejl inte kan radera eller ändra min post.

  Scenario: Radbrytning i ämnet avvisas innan något skickas
    Given I am connected to a mailbox
    When I search with subject "x\r\nZZ1 EXPUNGE"
    Then the search should be rejected with an error that mentions "subject"
    And no command should have been sent to the server

  Scenario: Radbrytning i avsändaren avvisas innan något skickas
    Given I am connected to a mailbox
    When I search with from_addr "a@b.se\nZZ1 DELETE INBOX"
    Then the search should be rejected with an error that mentions "from_addr"
    And no command should have been sent to the server

  Scenario: Ett datum med ett påhängt kommando avvisas
    Given I am connected to a mailbox
    When I search with since "01-Jan-2020\r\nZZ3 UID STORE 1:* +FLAGS (\Deleted)"
    Then the search should be rejected with an error that mentions "since"
    And no command should have been sent to the server

  Scenario: Ett datum i okänt format avvisas i stället för att ge tomt svar
    Given I am connected to a mailbox
    When I search with before "2024/01/05"
    Then the search should be rejected with an error that mentions "YYYY-MM-DD"
    And no command should have been sent to the server

  Scenario: Ett ISO-datum skickas i IMAP-format
    Given I am connected to a mailbox
    When I search with since "2024-01-15"
    Then the server should have received the search criterion "SINCE 15-Jan-2024"
