Feature: wait_for_new_email keeps its time limit even when Bridge hangs
  As a model waiting for an email with a time limit
  I want an answer within roughly the time I gave
  so that a Bridge that hangs does not lock me, or other tools, for minutes.

  Without a watcher the tool asks Bridge directly. Every step (greeting,
  SELECT, SEARCH) has the IMAP time limit, but the wait as a whole must not run
  more than a few seconds over timeout_seconds.

  Scenario: Bridge hangs in the middle of the search
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And watching is switched off and the IMAP time limit is 10 seconds
    And check_new_emails has been called for INBOX
    And Bridge hangs on "UID SEARCH"
    When I wait for new emails in INBOX for at most 1 seconds
    Then the call should have given an error that Bridge did not answer within 5 seconds
    And the tools' shared connection should be released
    When Bridge answers again
    And I call check_new_emails for INBOX
    Then the response should contain no emails

  Scenario: Bridge accepts the connection but never sends a greeting
    Given a Bridge that accepts connections but never answers
    And watching is switched off and the IMAP time limit is 10 seconds
    When I wait for new emails in INBOX for at most 1 seconds
    Then the call should have given an error that Bridge did not answer within 5 seconds
    And the tools' shared connection should be released
