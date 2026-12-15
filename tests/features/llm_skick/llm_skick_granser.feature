Feature: Limits on the number of recipients and sends per hour
  As a user who lets an LLM send email for me
  I want the number of recipients per email and the number of sends per hour to be limited
  so that a runaway loop or a prompt injection cannot send mass mailings.

  Scenario: An email to more recipients than the limit is refused
    Given an SMTP client for an account with the setting "max_recipients" set to "3"
    When the code sends an email to 4 different recipients
    Then the call should be refused with an error that mentions "PROTONMAIL_MAX_RECIPIENTS"
    And the error should mention "4 mottagare"
    And Bridge should not have been contacted

  Scenario: An email to exactly as many recipients as the limit is sent
    Given an SMTP client for an account with the setting "max_recipients" set to "3"
    When the code sends an email to 3 different recipients
    Then the tool should answer without an error

  Scenario: The default limit is 50 recipients per email
    Given an SMTP client for an account without limits
    When the code sends an email to 51 different recipients
    Then the call should be refused with an error that mentions "högst 50"

  Scenario: When the hourly limit is reached the next send is refused and the error says when it works again
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "2"
    When the code sends 2 emails in a row
    And 10 minutes pass
    And the code sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_MAX_SENDS_PER_HOUR"
    And the error should mention "om 50 minuter"
    And only 2 emails should have been sent

  Scenario: The limit slides — an hour after the first send it works again
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "2"
    When the code sends 2 emails in a row
    And 61 minutes pass
    And the code sends an email to "anna@exempel.se"
    Then the tool should answer without an error
    And only 3 emails should have been sent

  Scenario: A refused send does not count against the hourly limit
    Given an SMTP client for an account with the setting "max_sends_per_hour" set to "1"
    And the setting "allowed_recipients" is set to "@exempel.se"
    When the code sends an email to "ond@annat.se"
    And the code sends an email to "anna@exempel.se"
    Then the tool should answer without an error
    And only 1 emails should have been sent
