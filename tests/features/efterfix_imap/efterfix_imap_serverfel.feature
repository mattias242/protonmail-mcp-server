Feature: Server errors when listing and fetching show up as errors
  As an MCP client
  I want to know when Bridge refuses a listing or a fetch, with Bridge's explanation,
  so that I do not believe the mailbox is empty or that an email does not exist.

  Scenario: Bridge refuses LIST
    Given Bridge refuses LIST with "sync in progress"
    When I list the mailboxes
    Then the tool should give an error that mentions "sync in progress"

  Scenario: Bridge refuses FETCH when a page is listed
    Given the email with UID "3" is in "INBOX"
    And Bridge refuses FETCH with "backend unavailable"
    When I list the emails in "INBOX"
    Then the tool should give an error that mentions "backend unavailable"

  Scenario: Bridge refuses the fetch of an email that exists
    Given the email with UID "4" is in "INBOX"
    And Bridge refuses FETCH with "failed to build message"
    When I fetch the email with UID "4" in "INBOX"
    Then the tool should give an error that mentions "failed to build message"
    And the error should not claim that the email is missing

  Scenario: Bridge refuses the fetch of the headers
    Given the email with UID "4" is in "INBOX"
    And Bridge refuses FETCH with "failed to build message"
    When I fetch the headers for UID "4" in "INBOX"
    Then the tool should give an error that mentions "failed to build message"
    And the error should not claim that the email is missing

  Scenario: A UID that does not exist still gives "Inget meddelande"
    Given the email with UID "4" is in "INBOX"
    When I fetch the email with UID "5" in "INBOX"
    Then the tool should give an error that mentions "Inget meddelande med UID 5"
