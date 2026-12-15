Feature: A configurable IMAP timeout
  As a user with a large account
  I want to be able to give slow searches more time
  so that a SEARCH in All Mail is not cut off after 10 seconds.

  Scenario: The default time is enough for Bridge's search times
    Given no IMAP timeout is set
    When the settings are read
    Then the IMAP timeout should be 30 seconds

  Scenario: The timeout can be raised via an environment variable
    Given PROTONMAIL_IMAP_TIMEOUT is "120"
    When the settings are read
    Then the IMAP timeout should be 120 seconds

  Scenario: The IMAP client uses the configured timeout
    Given PROTONMAIL_IMAP_TIMEOUT is "60"
    When the IMAP client is created
    Then the client's command timeout should be 60 seconds
    And the client's timeout for UID commands should be 60 seconds
