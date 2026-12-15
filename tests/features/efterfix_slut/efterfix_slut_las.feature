Feature: Other tools work while a permanent deletion waits for Bridge
  As an MCP client
  I want to be able to use other tools while delete_email(permanent=True) waits
  up to 45 s for Bridge to carry out a deletion that was first refused with Code=2501,
  since the wait only concerns Bridge's event fetching and does not need the connection.

  Scenario: Another tool answers while the deletion waits
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<b@x>" is in "INBOX" with UID "1"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and the emails remain
    When I delete the UID list "5" in "Trash" permanently and at the same time mark UID "1" in "INBOX" as read
    Then the flag change should have answered while the deletion was still waiting
    And the tool should give an error that mentions "finns kvar i Trash"
