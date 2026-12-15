Feature: A removed star shows in Starred at once
  As an MCP client
  I want an email to disappear from Starred when I remove the star
  even if Bridge fetches the change from Proton only a minute later.

  Scenario: Unflagging in INBOX removes the email from Starred but not from INBOX
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should not be starred
    And the email "<a@x>" should only be in "INBOX"
    And Bridge should never have received EXPUNGE without a UID

  Scenario: Unflagging with the UID from Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "7" in "Starred"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should only be in "INBOX"

  Scenario: Other starred emails stay in Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    And the email "<b@x>" is starred with UID "2" in "INBOX" and UID "8" in Starred
    When I remove the star from the UID list "1" in "INBOX"
    Then the tool should answer that UID "1" succeeded
    And the email "<b@x>" should only be in "INBOX, Starred"
