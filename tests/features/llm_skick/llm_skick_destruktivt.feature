Feature: Spärr mot destruktiva ändringar (PROTONMAIL_ALLOW_DESTRUCTIVE)
  Som användare som låter en LLM arbeta på egen hand med min e-post
  vill jag kunna låta den läsa, märka och skriva utkast men aldrig flytta,
  radera, byta namn på eller ersätta något,
  så att ett mejl med dolda instruktioner inte kan få den att förstöra min brevlåda.

  Scenario Outline: Med spärren vägras varje destruktivt verktyg innan Bridge kontaktas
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

  Scenario: Med spärren vägras även permanent radering ur Trash
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM deletes UID "5" in "Trash" permanently
    Then the call should be refused with an error that mentions "PROTONMAIL_ALLOW_DESTRUCTIVE=false"
    And Bridge should not have been contacted

  Scenario: Felet säger vad LLM:en kan göra i stället
    Given the server runs with the setting "allow_destructive" set to "false"
    When the LLM calls the tool "update_draft"
    Then the error should mention "create_draft"
    And the error should mention "Inget har ändrats"

  Scenario Outline: Med spärren fungerar skrivningar som inte förstör något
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

  Scenario: Med spärren och draft_only får LLM:en läsa och skriva utkast men inte skicka
    Given the server runs with the setting "allow_destructive" set to "false"
    And the setting "send_mode" is set to "draft_only"
    And Bridge saves new drafts in Drafts with UID "12"
    When the LLM calls the tool "create_draft"
    Then the tool should answer without an error
    And a new draft should have been saved in Drafts

  Scenario: Spärren gäller även om ett verktyg skulle glömma den
    Given an IMAP client for an account with the setting "allow_destructive" set to "false"
    When the code directly in the IMAP client moves UID "5" in "INBOX" to "Archive"
    Then the call should be refused with an error that mentions "PROTONMAIL_ALLOW_DESTRUCTIVE=false"
    And Bridge should not have been contacted

  Scenario: Utan inställningen flyttar och raderar servern som förut
    Given the server runs without limits
    When the LLM calls the tool "move_email"
    Then the call should not have been refused by the guard against destructive changes
