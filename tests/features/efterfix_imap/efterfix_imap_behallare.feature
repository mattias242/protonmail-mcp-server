Feature: Containers such as Folders and Labels give an error instead of an empty mailbox
  As an MCP client
  I want to know when I ask for a container instead of a mailbox,
  since Bridge answers as if it were an empty mailbox.

  Scenario: Status of the container Folders
    Given Bridge shows "Folders" as a container
    When I fetch the status of "Folders"
    Then the tool should give an error that mentions "Folders är en behållare, inte en mapp"

  Scenario: The email list of the container Labels
    Given Bridge shows "Labels" as a container
    When I list the emails in "Labels"
    Then the tool should give an error that mentions "Labels är en behållare, inte en mapp"

  Scenario: Search in a container
    Given Bridge shows "Folders" as a container
    When I search for unread messages in "Folders"
    Then the tool should give an error that mentions "är en behållare"

  Scenario: An email in a container
    Given Bridge shows "Labels" as a container
    When I fetch the email with UID "1" in "Labels"
    Then the tool should give an error that mentions "är en behållare"

  Scenario: An ordinary empty mailbox is still just empty
    Given Bridge shows "Folders" as a container
    And the folder "Folders/Tom" exists and is empty
    When I fetch the status of "Folders/Tom"
    Then the status should be 0 emails and 0 unread

  Scenario: A mailbox with email costs no extra listing
    Given the email with UID "3" is in "INBOX"
    When I list the emails in "INBOX"
    Then Bridge should not have received "LIST"
