Feature: Skickläge (PROTONMAIL_SEND_MODE)
  Som användare som låter en LLM hjälpa till med e-post
  vill jag kunna bestämma att den bara får skriva utkast, eller inte ens det,
  så att inget mejl går iväg utan att jag själv har granskat och skickat det.

  Scenario Outline: I läget draft_only vägras allt som skickar, med hänvisning till utkasten
    Given the server runs with the setting "send_mode" set to "draft_only"
    When the LLM calls the tool "<verktyg>"
    Then the call should be refused with an error that mentions "PROTONMAIL_SEND_MODE=draft_only"
    And the error should point to "create_draft", "create_reply_draft" and "create_forward_draft"
    And Bridge should not have been contacted

    Examples:
      | verktyg        |
      | send_email     |
      | reply_to_email |
      | forward_email  |
      | send_draft     |

  Scenario: I läget draft_only får LLM:en skapa utkast
    Given the server runs with the setting "send_mode" set to "draft_only"
    And Bridge saves drafts in Drafts with UID "12"
    When the LLM calls the tool "create_draft"
    Then the tool should answer without an error
    And the draft should have been saved in Drafts

  Scenario: I läget draft_only vägrar SMTP-klienten även om ett verktyg skulle glömmas
    Given an SMTP client for an account with the setting "send_mode" set to "draft_only"
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_SEND_MODE=draft_only"
    And Bridge should not have been contacted

  Scenario Outline: I läget disabled vägras både skick och utkast
    Given the server runs with the setting "send_mode" set to "disabled"
    When the LLM calls the tool "<verktyg>"
    Then the call should be refused with an error that mentions "PROTONMAIL_SEND_MODE=disabled"
    And Bridge should not have been contacted

    Examples:
      | verktyg              |
      | send_email           |
      | send_draft           |
      | create_draft         |
      | create_reply_draft   |
      | create_forward_draft |
      | update_draft         |

  Scenario: I läget disabled fungerar flytt och märkning som vanligt
    Given the server runs with the setting "send_mode" set to "disabled"
    When the LLM calls the tool "move_email"
    Then the call should not have been refused by the send mode

  Scenario: Standardläget skickar som förut
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the email should have been sent to "anna@exempel.se"
