Feature: send_draft expects Bridge itself to remove the sent draft
  As a user who sends a reviewed draft
  I want the response to say correctly whether the draft was removed
  so that I do not get a false warning when Bridge has already removed it.

  Bridge adds <the-draft-id@protonmail.internalid> to References when a draft
  is fetched, and itself removes the referenced draft after a successful send.

  Background:
    Given my account is "me@proton.me"
    And a draft from Proton with the internal id "utkast-7" to "asa@example.se"

  Scenario: If Bridge has already removed the draft it counts as removed
    Given Bridge removes the draft from Drafts when it is sent
    When I send the draft
    Then the SMTP recipients should be "asa@example.se"
    And Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: If the draft is still there after the send, send_draft removes it
    When I send the draft
    Then Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning

  Scenario: If Bridge removes the draft while send_draft deletes it there is no warning
    Given Bridge removes the draft and answers NO when send_draft deletes it
    When I send the draft
    Then Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning

  Scenario: If Bridge has removed the draft in Proton but not yet synced Drafts there is no warning
    Given Bridge answers NO to "EXPUNGE"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se"
    And the response should say that the draft was removed without a warning
    And the response should explain that Bridge removes the draft itself

  Scenario: Proton's internal headers are not sent, but the reference Bridge needs is kept
    When I send the draft
    Then the sent email should lack headers starting with "X-Pm-"
    And the sent email's "References" should contain "<utkast-7@protonmail.internalid>"
