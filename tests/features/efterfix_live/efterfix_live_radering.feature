Feature: Permanent deletion reports what actually happened
  As an MCP client
  I want delete_email(permanent=True) to answer "deleted" when the emails are gone
  and no drafts to remain invisible in All Mail,
  even when Bridge first refuses the deletion and carries it out when it syncs with Proton.

  Scenario: Bridge refuses with Code=2501 but deletes anyway
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<b@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" but still deletes shortly afterwards
    When I delete the UID list "5, 6" in "Trash" permanently
    Then the tool should answer that UID "5, 6" succeeded
    And the email "<a@x>" should not be in any view, not even All Mail
    And Bridge should never have received EXPUNGE without a UID

  Scenario: The email is still there after the wait and is reported as failed
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and the emails remain
    When I delete the email with UID "5" in "Trash" permanently
    Then the tool should give an error that mentions "finns kvar i Trash"
    And the email "<a@x>" should only be in "Trash, All Mail"

  Scenario: A draft that becomes orphaned in All Mail is deleted via Trash
    Given the draft "<d@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" but still deletes shortly afterwards
    When I delete the email with UID "6" in "Trash" permanently
    Then the tool should answer that it succeeded
    And the email "<d@x>" should not be in any view, not even All Mail
