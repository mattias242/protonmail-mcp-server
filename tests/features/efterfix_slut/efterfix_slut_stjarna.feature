Feature: Removing a star does not touch another email's star
  As an MCP client
  I want unflag_email to remove the star only from the email I gave,
  even when another email has the same Message-ID, time and size and is starred.

  Scenario: Unflagging an unstarred email leaves the twin's star in place
    Given the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is starred in "Archive" with UID "3" and in Starred with UID "7"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "tvillingen" should be starred
    And the email "tvillingen" should only be in "Archive, Starred"

  Scenario: Even without X-Pm-Internal-Id the twin's star is left in place
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is starred in "Archive" with UID "3" and in Starred with UID "7"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "tvillingen" should be starred
    And the email "tvillingen" should only be in "Archive, Starred"

  Scenario: The unflagged email still disappears from Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should not be starred
    And the email "<a@x>" should only be in "INBOX"
