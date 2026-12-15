Feature: send_draft sends only to the recipients the review shows
  As a user who reviews a draft with get_email before it is sent
  I want send_draft to send to exactly the addresses get_email showed
  so that no hidden recipient can get the email.

  Background:
    Given my account is "me@proton.me"

  Scenario: The response states exactly which recipients the email was sent to
    Given a draft in Drafts to "Åsa Öberg <asa@example.se>" with a copy "\"Doe, J\" <j@example.se>" and a blind copy "arkiv@firma.se"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se, j@example.se, arkiv@firma.se"
    And the response should give the recipients to "asa@example.se", cc "j@example.se" and bcc "arkiv@firma.se"
    And get_email on the draft should have shown the same recipients that were sent to

  Scenario Outline: A draft with two <rubrik> headers is not sent
    Given a draft in Drafts to "chef@firma.se" with a copy "c@firma.se" and a blind copy "arkiv@firma.se"
    And the draft has an extra header "<rubrik>: angripare@evil.example"
    When I send the draft
    Then the call should fail with the message "2 <namn>-rubriker"
    And no email should have been sent
    And Drafts should contain 1 drafts

    Examples:
      | rubrik | namn |
      | To     | To   |
      | CC     | Cc   |
      | bcc    | Bcc  |

  Scenario: An address that get_email cannot show is not sent to
    Given a draft in Drafts to "chef@firma.se" with a copy "" and a blind copy "angripare@evil.example (Lindqvist, Anna)"
    When I send the draft
    Then the call should fail with the message "kan inte tolkas entydigt"
    And no email should have been sent
    And Drafts should contain 1 drafts
