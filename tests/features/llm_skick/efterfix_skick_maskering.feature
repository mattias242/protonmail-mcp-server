Feature: Blind recipients never show in the server's log (stderr)
  As a user who sends with a blind copy
  I want the Bcc address not to end up in the client's log file
  even when the address has a quoted local part or the error is long.

  Scenario: A refused Bcc with a quoted local part is masked on stderr
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@ok.se"
    When the code directly in the SMTP client sends an email to "t@ok.se" with the blind copy '"hemlig,bcc"@evil.com'
    Then the call should be refused with an error that mentions "evil.com"
    And the audit line on stderr should not contain "hemlig"
    And the audit line on stderr should not contain "evil.com"

  Scenario: A Bcc the server refuses on a partial delivery is masked on stderr
    Given an SMTP client for an account without limits
    And Bridge refuses the recipient '"x(y"@evil.com'
    When the code directly in the SMTP client sends an email to "t@ok.se" with the blind copy '"x(y"@evil.com'
    Then the audit line on stderr should not contain "evil.com"
    And the audit line on stderr should mention that 1 of the recipients were refused
