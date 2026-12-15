Feature: A failed follow-up step does not turn a successful call into an error
  As an MCP client
  I want unflag_email and delete_email(permanent=True) to report what actually
  happened when a follow-up step hangs or the connection breaks, instead of the whole call
  looking failed or what is already done disappearing from the response.

  Scenario: A timeout when the email is removed from Starred does not turn the unflagging into an error
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    And Bridge does not answer searches in "Starred"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the response should have an explanation that mentions "Starred"
    And the email "<a@x>" should not be starred

  Scenario: A timeout in the check in All Mail gives one error per email, not one error for the whole deletion
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    And Bridge does not answer searches in "All Mail"
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
