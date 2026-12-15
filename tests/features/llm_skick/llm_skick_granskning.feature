Feature: An audit log of sends and changes
  As a user who lets an LLM work with my account
  I want to be able to see afterwards what was sent and changed, and when,
  without the log itself leaking the content of my emails or the password.
  The line on stderr (which the client often saves in its log file) has only the number of
  recipients; the addresses — Bcc too — are only in the explicit audit file.

  Scenario: A send is logged as a JSON line without subject, body or password
    Given an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hemligt ämne" and the text "Hemlig text"
    Then the audit log should have a line with the action "send" and the result "ok"
    And the line should have the recipient count 1 but not the address "anna@exempel.se", and the email's Message-ID
    And the line should not contain "Hemligt ämne", "Hemlig text" or the password

  Scenario: A refused send is logged with the result error
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code sends an email to "ond@annat.se" with the subject "Hej" and the text "Hej"
    Then the audit log should have a line with the action "send" and the result "error"
    And the line should have the recipient count 1 but not the address "ond@annat.se"

  Scenario: A move via a tool is logged with tool, mailbox and UID
    Given Bridge has the emails with UID "5" in every mailbox
    When the LLM moves UID "5" in "INBOX" to "Archive"
    Then the audit log should have a line with the action "move_message" and the result "ok"
    And the line should have the tool "move_email", the mailbox "INBOX" and the UIDs "5"

  Scenario: A bulk move where an email is missing is logged with those that succeeded
    Given Bridge has the emails with UID "5" in every mailbox
    When the code moves the UIDs "5,6" in "INBOX" to "Archive" with a bulk move
    Then the audit log should have a line with the action "move" and the result "error"
    And the line should say that UID "5" succeeded and UID "6" failed

  Scenario: A tool refused by the write protection is logged
    Given the server runs with the setting "read_only" set to "true"
    When the LLM calls the tool "delete_email"
    Then the audit log should have a line with the action "tool_call" and the result "error"
    And the line should have the tool "delete_email"

  Scenario: With PROTONMAIL_AUDIT_LOG the lines are also written to a file only the owner can read
    Given the audit log is to be written to a file that does not exist yet
    And an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hej" and the text "Hej"
    Then the file should have mode 0600
    And the file should contain a JSON line with the action "send"
    And the file's line should have the recipients "anna@exempel.se"

  Scenario: The audit log is never written through a symlink
    Given the audit log is to be written to a symlink that points to another file
    And an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hej" and the text "Hej"
    Then the email should have been sent to "anna@exempel.se"
    And the file the symlink points to should be untouched
    And a warning about the audit log should have been logged
