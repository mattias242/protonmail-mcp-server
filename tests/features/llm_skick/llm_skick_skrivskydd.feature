Feature: A read-only account (PROTONMAIL_READ_ONLY)
  As a user who lets an LLM read my email
  I want to be able to make the account read-only for the server
  so that a runaway loop or a prompt injection cannot move, delete,
  flag, create drafts or send anything.

  Scenario: Reading tools work as usual when the account is read-only
    Given the server runs with the setting "read_only" set to "true"
    And Bridge has the mailbox "INBOX"
    When the LLM calls the tool "list_mailboxes"
    Then the tool should answer without an error

  Scenario Outline: Writing tools are refused before Bridge is contacted
    Given the server runs with the setting "read_only" set to "true"
    When the LLM calls the tool "<verktyg>"
    Then the call should be refused with an error that mentions "PROTONMAIL_READ_ONLY"
    And Bridge should not have been contacted

    Examples:
      | verktyg        |
      | move_email     |
      | delete_email   |
      | mark_email_read |
      | flag_email     |
      | add_label      |
      | create_folder  |
      | rename_folder  |
      | create_draft   |
      | update_draft   |
      | send_draft     |
      | send_email     |
      | reply_to_email |
      | forward_email  |

  Scenario: The IMAP client refuses writes even if a tool were to forget
    Given an IMAP client for an account with the setting "read_only" set to "true"
    When the code directly in the IMAP client moves UID "5" in "INBOX" to "Archive"
    Then the call should be refused with an error that mentions "PROTONMAIL_READ_ONLY"
    And Bridge should not have been contacted

  Scenario: The SMTP client refuses sends even if a tool were to forget
    Given an SMTP client for an account with the setting "read_only" set to "true"
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_READ_ONLY"
    And Bridge should not have been contacted

  Scenario: Without the setting emails are sent as before
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the email should have been sent to "anna@exempel.se"
