Feature: An address with the visible marking of a hidden character is refused understandably
  As a user whose email display writes hidden characters in addresses as "[U+E0041]"
  I want an LLM that copies such a displayed address to get an understandable error
  instead of the email being sent to another address.
  (The addresses in this scenario are exactly as they are sent, with the square brackets.)

  Scenario: send_email to a copied address with "[U+" is refused
    Given an SMTP client for an account without limits
    When the LLM sends an email to the copied address "boss[U+E0041]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And the error should mention "[U+"
    And no email should have been sent

  Scenario: A reply with a copied address in the copy is refused
    Given INBOX has an ordinary email with UID "5" from "kund@exempel.se"
    When the LLM replies to UID "5" in "INBOX" with a copy to the copied address "boss[u+e0041]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: A draft to a copied address is not saved
    Given an SMTP client for an account without limits
    When the LLM creates a draft to the copied address "boss[U+202E]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved

  Scenario: A draft whose recipient has the visible marking is not sent
    Given Drafts has a draft with UID "7" to the copied address "boss[U+E0041]@company.com"
    When the LLM sends the draft with UID "7"
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And no email should have been sent

  Scenario: A reply to an original whose Reply-To has raw tag characters is refused
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041]@company.com"
    When the LLM replies to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent
