Feature: The watcher misses no email that arrives while it fetches or renews
  As a model waiting for new email
  I want every new email to show up at once
  so that I do not answer "no new email" when an email has in fact arrived.

  Bridge sends queued updates (* n EXISTS) in the response to the next command
  in the mailbox and never again. If an email arrives while the watcher searches or
  fetches, the EXISTS ends up in that response instead of in IDLE. If it arrives between
  DONE and OK during the renewal, it ends up in the IDLE queue of the round that is just
  ending.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: An email that arrives while the watcher fetches another shows up at once
    Given watching INBOX has started with renewal every 60.0 seconds
    When an email arrives in INBOX and another arrives while the watcher fetches the first
    Then the event queue for INBOX should contain the UIDs "4,5" within 2.0 seconds

  Scenario: An email that arrives while the watcher searches shows up at once
    Given watching INBOX has started with renewal every 60.0 seconds
    When an email arrives in INBOX and another arrives while the watcher searches for the first
    Then the event queue for INBOX should contain the UIDs "4,5" within 2.0 seconds

  Scenario: An email that arrives just as IDLE is renewed shows up at once
    Given watching INBOX has started with renewal every 0.3 seconds
    When an email arrives in INBOX just as IDLE is renewed
    Then the event queue for INBOX should contain the UIDs "4" within 2.0 seconds

  Scenario: check_new_emails shows the email that arrived during the fetch
    Given watching INBOX has started with renewal every 60.0 seconds
    And check_new_emails has been called for INBOX
    When an email arrives in INBOX and another arrives while the watcher fetches the first
    And 1.0 seconds have passed
    And I call check_new_emails for INBOX
    Then the response should contain the UIDs "5,4"
