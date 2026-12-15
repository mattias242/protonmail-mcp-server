Feature: Recipient addresses with hidden characters are refused in every send and draft path
  As a user who checks who an email goes to
  I want an address with invisible characters (tag characters, bidi control characters,
  zero-width characters and other format characters) never to become a recipient
  so that the email does not go to another mailbox than the one I see.
  ([U+XXXX] in the addresses stands for the invisible character with that code point.)

  Scenario Outline: send_email refuses an address with hidden characters
    Given an SMTP client for an account without limits
    When the LLM sends an email to the address "<adress>"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

    Examples:
      | adress                          |
      | boss[U+E0041][U+E0042]@company.com |
      | b‮oss@company.com          |
      | boss​@company.com          |
      | boss­@company.com          |
      | boss⁦@company.com          |

  Scenario: A reply to a Reply-To with tag characters is refused
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041][U+E0042]@company.com"
    When the LLM replies to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: A reply draft to a Reply-To with tag characters is not saved
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041][U+E0042]@company.com"
    When the LLM creates a reply draft to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved

  Scenario: A forward to an address with bidi control characters is refused
    Given INBOX has an email with UID "5" with the reply address "kund@exempel.se"
    When the LLM forwards UID "5" in "INBOX" to the address "b‮oss@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: A draft with a hidden recipient is not sent with send_draft
    Given Drafts has a draft with UID "7" to "boss​@company.com"
    When the LLM sends the draft with UID "7"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: create_draft refuses a blind copy with hidden characters
    Given an SMTP client for an account without limits
    When the LLM creates a draft to "anna@exempel.se" with a blind copy to the address "spion[U+E0041]@ond.example"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved
