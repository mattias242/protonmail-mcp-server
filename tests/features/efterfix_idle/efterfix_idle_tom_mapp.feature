Feature: New email in an empty mailbox
  As a model keeping an eye on a mailbox that is often empty (inbox zero, a label)
  I want the tools and the watcher to work even when the mailbox is empty
  so that I do not get an error instead of "no new email".

  Bridge answers "NO no such message" to UID SEARCH UID n:* in a mailbox without
  email, instead of an empty response.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And Bridge has the empty mailbox "Labels/Tom" and the mailbox "Folders/Kunder" with the email 7

  Scenario: check_new_emails in an empty mailbox that is not watched
    Given the server only watches INBOX
    And check_new_emails has been called for "Labels/Tom"
    When I call check_new_emails for "Labels/Tom"
    Then the response should contain no emails

  Scenario: wait_for_new_email in an empty mailbox that is not watched times out without an error
    Given the server only watches INBOX
    And check_new_emails has been called for "Labels/Tom"
    When I wait for new emails in "Labels/Tom" for at most 1 seconds
    Then the wait should have timed out without an error

  Scenario: An email that disappears from a watched empty mailbox before the watcher searches
    Given the server watches "Labels/Tom"
    When an email arrives in "Labels/Tom" and is moved away before the watcher has time to search
    Then the watcher should still watch "Labels/Tom" without errors
    When an email with the subject "Stannar" arrives in "Labels/Tom"
    Then the event queue for "Labels/Tom" should contain the email with the subject "Stannar"

  Scenario: The watcher reconnects to a mailbox that has been emptied
    Given the server watches "Folders/Kunder"
    When email 7 is moved out of "Folders/Kunder"
    And Bridge is restarted
    Then the watcher should have reconnected to "Folders/Kunder" without errors
