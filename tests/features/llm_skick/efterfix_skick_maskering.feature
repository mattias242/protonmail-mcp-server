Feature: Hemliga mottagare syns aldrig i serverns logg (stderr)
  Som användare som skickar med hemlig kopia
  vill jag att Bcc-adressen inte hamnar i klientens loggfil
  även när adressen har en citerad lokaldel eller felet är långt.

  Scenario: En vägrad Bcc med citerad lokaldel maskeras på stderr
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@ok.se"
    When the code directly in the SMTP client sends an email to "t@ok.se" with the blind copy '"hemlig,bcc"@evil.com'
    Then the call should be refused with an error that mentions "evil.com"
    And the audit line on stderr should not contain "hemlig"
    And the audit line on stderr should not contain "evil.com"

  Scenario: Bcc som servern vägrar vid delvis leverans maskeras på stderr
    Given an SMTP client for an account without limits
    And Bridge refuses the recipient '"x(y"@evil.com'
    When the code directly in the SMTP client sends an email to "t@ok.se" with the blind copy '"x(y"@evil.com'
    Then the audit line on stderr should not contain "evil.com"
    And the audit line on stderr should mention that 1 of the recipients were refused
