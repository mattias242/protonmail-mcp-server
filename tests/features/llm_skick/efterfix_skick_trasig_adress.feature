Feature: An address that no email can be built from gives an understandable error without a leak
  As a user who lets an LLM send with a blind copy
  I want a broken address to give the error "Ogiltig e-postadress"
  and the blind address not to be written to the server's log (stderr) as a stack trace.

  Scenario: A broken Bcc address is refused as invalid, without a stack trace in the log
    Given an SMTP client for an account without limits
    When the LLM sends an email to "a@b.se" with a blind copy '"<hemlig.chef\"@firma.se'
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And the error should not be an unexpected error
    And the server's log should not contain "hemlig.chef"
    And Bridge should not have been contacted

  Scenario: A draft with a broken Bcc address is not saved
    Given an SMTP client for an account without limits
    When the LLM creates a draft to "a@b.se" with a blind copy '"<hemlig.chef\"@firma.se'
    Then the call should be refused with an error that mentions "Ogiltig e-postadress"
    And the server's log should not contain "hemlig.chef"
    And Bridge should not have been contacted
