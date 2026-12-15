Feature: Att ta bort en stjärna rör inte ett annat mejls stjärna
  Som en MCP-klient
  vill jag att unflag_email bara tar bort stjärnan från det mejl jag angav,
  även när ett annat mejl har samma Message-ID, tid och storlek och är stjärnmärkt.

  Scenario: Avmarkering av ett ostjärnmärkt mejl lämnar tvillingens stjärna kvar
    Given the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is starred in "Archive" with UID "3" and in Starred with UID "7"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "tvillingen" should be starred
    And the email "tvillingen" should only be in "Archive, Starred"

  Scenario: Även utan X-Pm-Internal-Id lämnas tvillingens stjärna kvar
    Given Bridge does not show X-Pm-Internal-Id
    And the email "<a@x>" is in "INBOX" with UID "1" and in All Mail with UID "50"
    And another email "tvillingen" with the same Message-ID "<a@x>", time and size is starred in "Archive" with UID "3" and in Starred with UID "7"
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "tvillingen" should be starred
    And the email "tvillingen" should only be in "Archive, Starred"

  Scenario: Det avmarkerade mejlet försvinner fortfarande ur Starred
    Given the email "<a@x>" is starred with UID "1" in "INBOX" and UID "7" in Starred
    When I remove the star from UID "1" in "INBOX"
    Then the tool should answer that it succeeded
    And the email "<a@x>" should not be starred
    And the email "<a@x>" should only be in "INBOX"
