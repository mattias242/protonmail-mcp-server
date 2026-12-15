Feature: Mailbox names with special characters
  As an MCP client
  I want to be able to use mailboxes whose names contain "%", "*" or ".."
  since Proton allows them and there is no file system behind Bridge.

  Scenario: Names with percent, asterisk and two dots can be used
    Given Bridge lists the mailbox "Labels/100% klart"
    And Bridge lists the mailbox "Folders/Viktigt*"
    And Bridge lists the mailbox "Folders/v1..v2"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed

  Scenario: Names with a line break are rejected without contacting Bridge
    When I fetch the status of a mailbox whose name contains a line break
    Then the call should be rejected as an invalid mailbox name
    And Bridge should not have received any command
