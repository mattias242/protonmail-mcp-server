Feature: Send mode (PROTONMAIL_SEND_MODE)
  As a user who lets an LLM help with email
  I want to be able to decide that it may only write drafts, or not even that,
  so that no email goes out without me having reviewed and sent it myself.

  Scenario Outline: In the mode draft_only everything that sends is refused, with a pointer to the drafts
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

  Scenario: In the mode draft_only the LLM may create drafts
    Given the server runs with the setting "send_mode" set to "draft_only"
    And Bridge saves drafts in Drafts with UID "12"
    When the LLM calls the tool "create_draft"
    Then the tool should answer without an error
    And the draft should have been saved in Drafts

  Scenario: In the mode draft_only the SMTP client refuses even if a tool were to forget
    Given an SMTP client for an account with the setting "send_mode" set to "draft_only"
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the call should be refused with an error that mentions "PROTONMAIL_SEND_MODE=draft_only"
    And Bridge should not have been contacted

  Scenario Outline: In the mode disabled both sending and drafts are refused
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

  Scenario: In the mode disabled moving and flagging work as usual
    Given the server runs with the setting "send_mode" set to "disabled"
    When the LLM calls the tool "move_email"
    Then the call should not have been refused by the send mode

  Scenario: The default mode sends as before
    Given an SMTP client for an account without limits
    When the code directly in the SMTP client sends an email to "anna@exempel.se"
    Then the email should have been sent to "anna@exempel.se"
