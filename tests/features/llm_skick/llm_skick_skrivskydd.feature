Feature: Skrivskyddat konto (PROTONMAIL_READ_ONLY)
  Som användare som låter en LLM läsa min e-post
  vill jag kunna göra kontot skrivskyddat för servern
  så att en skenande loop eller en promptinjektion inte kan flytta, radera,
  märka, skapa utkast eller skicka något.

  Scenario: Läsande verktyg fungerar som vanligt när kontot är skrivskyddat
    Given the server runs with the setting "read_only" set to "true"
    And Bridge has the mailbox "INBOX"
    When the LLM calls the tool "list_mailboxes"
    Then the tool should answer without an error

  Scenario Outline: Skrivande verktyg vägras innan Bridge kontaktas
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

  Scenario: IMAP-klienten vägrar skrivningar även om ett verktyg skulle glömmas
    Given an IMAP client for an account with the setting "read_only" set to "true"
    When the code directly in the IMAP client moves UID "5" in "INBOX" to "Archive"
    Then the call should be refused with an error that mentions "PROTONMAIL_READ_ONLY"
    And Bridge should not have been contacted

  Scenario: SMTP-klienten vägrar skick även om ett verktyg skulle glömmas
    Given an SMTP client for an account with the setting "read_only" set to "true"
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_READ_ONLY"
    And Bridge should not have been contacted

  Scenario: Utan inställningen skickas mejl som förut
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the email should have been sent to "anna@exempel.se"
