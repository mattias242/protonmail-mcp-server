Feature: Mottagaradresser med dolda tecken vägras i alla skick- och utkastvägar
  Som användare som granskar vem ett mejl går till
  vill jag att en adress med osynliga tecken (taggtecken, bidi-styrtecken,
  nollbreddstecken och andra formattecken) aldrig blir en mottagare
  så att mejlet inte går till en annan brevlåda än den jag ser.
  ([U+XXXX] i adresserna står för det osynliga tecknet med den kodpunkten.)

  Scenario Outline: send_email vägrar en adress med dolda tecken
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

  Scenario: Svar till en Reply-To med taggtecken vägras
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041][U+E0042]@company.com"
    When the LLM replies to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: Svarsutkast till en Reply-To med taggtecken sparas inte
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041][U+E0042]@company.com"
    When the LLM creates a reply draft to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved

  Scenario: Vidarebefordran till en adress med bidi-styrtecken vägras
    Given INBOX has an email with UID "5" with the reply address "kund@exempel.se"
    When the LLM forwards UID "5" in "INBOX" to the address "b‮oss@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: Ett utkast med en dold mottagare skickas inte med send_draft
    Given Drafts has a draft with UID "7" to "boss​@company.com"
    When the LLM sends the draft with UID "7"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: create_draft vägrar en hemlig kopia med dolda tecken
    Given an SMTP client for an account without limits
    When the LLM creates a draft to "anna@exempel.se" with a blind copy to the address "spion[U+E0041]@ond.example"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved
