Feature: A block on destructive changes (PROTONMAIL_ALLOW_DESTRUCTIVE)
  As a user who lets an LLM work on its own with my email
  I want to be able to let it read, flag and write drafts but never move,
  delete, rename or replace anything,
  so that an email with hidden instructions cannot get it to destroy my mailbox.

  Scenario Outline: With the block every destructive tool is refused before Bridge is contacted
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM calls the tool "<verktyg>"
    Then the call should be refused with an error that mentions "PROTONMAIL_ALLOW_DESTRUCTIVE=false"
    And the error should mention "<verktyg>"
    And Bridge should not have been contacted

    Examples:
      | verktyg       |
      | move_email    |
      | delete_email  |
      | delete_folder |
      | rename_folder |
      | remove_label  |
      | update_draft  |

  Scenario: With the block permanent deletion from Trash is refused too
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM deletes UID "5" in "Trash" permanently
    Then the call should be refused with an error that mentions "PROTONMAIL_ALLOW_DESTRUCTIVE=false"
    And Bridge should not have been contacted

  Scenario: The error says what the LLM can do instead
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM calls the tool "update_draft"
    Then the error should mention "create_draft"
    And the error should mention "Inget har ändrats"

  Scenario Outline: With the block writes that destroy nothing work
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM calls the tool "<verktyg>"
    Then the call should not have been refused by the guard against destructive changes

    Examples:
      | verktyg         |
      | mark_email_read |
      | flag_email      |
      | add_label       |
      | create_folder   |
      | send_email      |

  Scenario: With the block and draft_only the LLM may read and write drafts but not send
    Given the server runs with the setting "allow_destructive" set to "false"
    And the setting "send_mode" is set to "draft_only"
    And Bridge saves new drafts in Drafts with UID "12"
    When the LLM calls the tool "create_draft"
    Then the tool should answer without an error
    And a new draft should have been saved in Drafts

  Scenario: The block applies even if a tool were to forget it
    Given an IMAP client for an account with the setting "allow_destructive" set to "false"
    When the code directly in the IMAP client moves UID "5" in "INBOX" to "Archive"
    Then the call should be refused with an error that mentions "PROTONMAIL_ALLOW_DESTRUCTIVE=false"
    And Bridge should not have been contacted

  Scenario: Without the setting the server moves and deletes as before
    Given the server runs without limits
    When the LLM calls the tool "move_email"
    Then the call should not have been refused by the guard against destructive changes
