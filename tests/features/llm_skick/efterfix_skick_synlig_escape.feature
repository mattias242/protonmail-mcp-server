Feature: En adress med den synliga märkningen av ett dolt tecken vägras begripligt
  Som användare vars mejlvisning skriver dolda tecken i adresser som "[U+E0041]"
  vill jag att en LLM som kopierar en sådan visad adress får ett begripligt fel
  i stället för att mejlet skickas till en annan adress.
  (Adresserna i det här scenariot står exakt som de skickas, med hakparenteserna.)

  Scenario: send_email till en kopierad adress med "[U+" vägras
    Given an SMTP client for an account without limits
    When the LLM sends an email to the copied address "boss[U+E0041]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And the error should mention "[U+"
    And no email should have been sent

  Scenario: Ett svar med en kopierad adress i kopia vägras
    Given INBOX has an ordinary email with UID "5" from "kund@exempel.se"
    When the LLM replies to UID "5" in "INBOX" with a copy to the copied address "boss[u+e0041]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent

  Scenario: Ett utkast till en kopierad adress sparas inte
    Given an SMTP client for an account without limits
    When the LLM creates a draft to the copied address "boss[U+202E]@company.com"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no draft should have been saved

  Scenario: Ett utkast vars mottagare har den synliga märkningen skickas inte
    Given Drafts has a draft with UID "7" to the copied address "boss[U+E0041]@company.com"
    When the LLM sends the draft with UID "7"
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And no email should have been sent

  Scenario: Svar till ett original vars Reply-To har råa taggtecken vägras
    Given INBOX has an email with UID "5" with the reply address "boss[U+E0041]@company.com"
    When the LLM replies to UID "5" in "INBOX"
    Then the call should be refused with an error that mentions "dolda tecken"
    And no email should have been sent
