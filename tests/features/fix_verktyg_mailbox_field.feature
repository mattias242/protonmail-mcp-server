Feature: The responses say which mailbox a UID belongs to
  As an MCP client
  I want every email in the responses to state its mailbox
  since a UID is only unique within a mailbox and the same number in INBOX is another email.

  Scenario: Emails listed in a label state the label as their mailbox
    Given the label "Labels/Kvitto" contains the email with UID "14"
    When I list emails in "Labels/Kvitto"
    Then every email in the list should have mailbox "Labels/Kvitto"
    And the response should give mailbox "Labels/Kvitto"

  Scenario: Search hits state the mailbox they were found in
    Given a search in "Starred" gives the email with UID "14"
    When I search emails in "Starred"
    Then every search hit should have mailbox "Starred"

  Scenario: A fetched email states its mailbox
    Given the email with UID "14" is in "Archive"
    When I fetch the email with UID "14" from "Archive"
    Then the email should have mailbox "Archive"
