Feature: Allowed recipients (PROTONMAIL_ALLOWED_RECIPIENTS)
  As a user who lets an LLM send email for me
  I want to be able to limit which addresses and domains it may send to
  so that a prompt injection cannot send my emails to a stranger.

  Scenario: An email to an allowed domain is sent
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se, chef@firma.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a copy to "chef@firma.se"
    Then the email should have been sent to "anna@exempel.se, chef@firma.se"

  Scenario: A single disallowed recipient stops the whole send
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a copy to "eva@annat.se"
    Then the call should be refused with an error that mentions "eva@annat.se"
    And the error should not mention "anna@exempel.se" as not allowed
    And Bridge should not have been contacted

  Scenario: The blind copy is checked too
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code directly in the SMTP client sends an email to "anna@exempel.se" with a blind copy to "spion@ond.example"
    Then the call should be refused with an error that mentions "spion@ond.example"
    And Bridge should not have been contacted

  Scenario: The domain is compared case-insensitively
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@Exempel.SE"
    When the code directly in the SMTP client sends an email to "anna@EXEMPEL.se"
    Then the email should have been sent to "anna@EXEMPEL.se"

  Scenario: An address in the list allows exactly that address only
    Given an SMTP client for an account with the setting "allowed_recipients" set to "bo@exempel.se"
    When the code directly in the SMTP client sends an email to "bob@exempel.se" with a copy to "bo@exempel.se.ond.example"
    Then the call should be refused with an error that mentions "bob@exempel.se"
    And the error should mention "bo@exempel.se.ond.example"

  Scenario: Internationalised domain names are compared in punycode
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exämple.se"
    When the code directly in the SMTP client sends an email to "user@xn--exmple-cua.se" with a copy to "van@EXÄMPLE.se"
    Then the email should have been sent to "user@xn--exmple-cua.se, van@xn--exmple-cua.se"

  Scenario: Drafts sent with send_draft are checked
    Given the server runs with the setting "allowed_recipients" set to "@exempel.se"
    And Drafts has the draft with UID "7" to "anna@exempel.se" and a blind copy to "spion@ond.example"
    When the LLM calls the tool "send_draft"
    Then the call should be refused with an error that mentions "spion@ond.example"
    And no email should have been sent

  Scenario: Forwards are checked
    Given the server runs with the setting "allowed_recipients" set to "@exempel.se"
    And INBOX has an email with UID "5" from "kund@exempel.se"
    When the LLM forwards UID "5" in "INBOX" to "extern@annat.se"
    Then the call should be refused with an error that mentions "extern@annat.se"
    And no email should have been sent

  Scenario: A mistyped entry in the list stops the server at start-up
    When the setting "allowed_recipients" is read as "@exempel.se, inte en adress"
    Then the setting should be rejected with an error that mentions "inte en adress"
