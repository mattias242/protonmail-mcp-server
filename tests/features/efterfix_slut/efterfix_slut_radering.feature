Feature: Permanent deletion counts as done only when the email is gone from All Mail
  As an MCP client
  I want delete_email(permanent=True) to answer "deleted" only for emails that really are deleted,
  since on Code=2501 Bridge aborts the whole batch before the deletion and then leaves
  ordinary emails in All Mail without a folder, invisible in every other mailbox.

  Scenario: An ordinary email in the same batch as an already deleted email is really deleted
    Given the email "<gone@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<gone@x>" is already deleted in Proton but still shows in Bridge
    And the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the UID list "5, 6" in "Trash" permanently
    Then the tool should answer that UID "5, 6" succeeded
    And the email "<keep@x>" should not be in any view, not even All Mail
    And the email "<gone@x>" should not be in any view, not even All Mail
    And Bridge should never have received EXPUNGE without a UID

  Scenario: A single ordinary email left in All Mail is deleted via Trash
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the email with UID "6" in "Trash" permanently
    Then the tool should answer that it succeeded
    And the email "<keep@x>" should not be in any view, not even All Mail

  Scenario: If All Mail cannot be checked it becomes an error instead of "deleted"
    Given the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    And Bridge refuses searches
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
    And the email "<keep@x>" should only be in "All Mail"

  Scenario: Several identical emails in All Mail mean the deletion cannot be confirmed
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<keep@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And another email "tvillingen" with the same Message-ID "<keep@x>", time and size is in "Archive" with UID "3"
    And the email "tvillingen" also shows in "All Mail" with UID "52"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and aborts the batch
    When I delete the UID list "6" in "Trash" permanently
    Then no UID should have succeeded
    And the tool should give an error that mentions "All Mail"
    And the email "tvillingen" should only be in "Archive, All Mail"
