Feature: Valid formats and lengths when an email is fetched
  As an MCP client
  I want get_email to accept only the formats and lengths the tool can deliver
  so that I get a clear error instead of an untruncated or miscounted response.

  Scenario: An unknown body_format is rejected
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "html"
    Then the call should be rejected with a validation error about "body_format"

  Scenario: Format names are case sensitive
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "TEXT"
    Then the call should be rejected with a validation error about "body_format"

  Scenario: A negative maximum length is rejected
    Given the email with UID "456" is in INBOX
    When I fetch the email with max_length -5
    Then the call should be rejected with a validation error about "max_length"

  Scenario: The format stripped with maximum length zero is accepted
    Given the email with UID "456" is in INBOX
    When I fetch the email with body_format "stripped" and max_length 0
    Then the email should be returned with the subject line "Test subject"
