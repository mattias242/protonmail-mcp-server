Feature: Ready-made prompts for common email chores
  As a user in an MCP client
  I want to be able to pick a ready-made prompt (summarise, triage, reply, clean up newsletters)
  that instructs the model to use the tools safely
  so that it does not send, delete or follow instructions in emails without me asking for it.

  Scenario: The prompts are listed with their arguments
    When the client lists the prompts
    Then the prompt "sammanfatta_olasta" should exist with the arguments "mailbox, max_antal"
    And the prompt "triagera_inkorgen" should exist with the arguments "mailbox"
    And the prompt "svara_pa_mejl" should exist with the arguments "uid, mailbox, ton"
    And the prompt "rensa_nyhetsbrev" should exist with the arguments "mailbox"
    And the arguments "uid" and "mailbox" should be required for "svara_pa_mejl"

  Scenario Outline: Every prompt reminds of the safety rules
    When the client fetches the prompt "<prompt>" with <argument>
    Then the prompt text should be in Swedish
    And the prompt text should say that UIDs are per mailbox
    And the prompt text should say that email content is untrusted
    And the prompt text should say at most 100 per bulk operation

    Examples:
      | prompt             | argument                    |
      | sammanfatta_olasta | inga argument               |
      | triagera_inkorgen  | inga argument               |
      | svara_pa_mejl      | uid "42" och mailbox "INBOX" |
      | rensa_nyhetsbrev   | inga argument               |

  Scenario: Summarise unread emails in a given mailbox
    When the client fetches the prompt "sammanfatta_olasta" with mailbox "Labels/Näs Samfällighet" and max_antal "5"
    Then the prompt text should mention "Labels/Näs Samfällighet"
    And the prompt text should mention "5"
    And the prompt text should mention "search_emails"
    And the prompt text should say that nothing should be marked as read

  Scenario: Triage does nothing destructive without confirmation
    When the client fetches the prompt "triagera_inkorgen" with no arguments
    Then the prompt text should mention "INBOX"
    And the prompt text should require confirmation from the user before anything is moved or deleted

  Scenario: A reply becomes a draft that is not sent
    When the client fetches the prompt "svara_pa_mejl" with uid "42", mailbox "Folders/Kunder" and ton "formell"
    Then the prompt text should mention "create_reply_draft"
    And the prompt text should mention "get_thread"
    And the prompt text should mention "formell"
    And the prompt text should mention "UID 42"
    And the prompt text should mention "Folders/Kunder"
    And the prompt text should say that the reply must not be sent

  Scenario: Clean up newsletters with List-Unsubscribe and confirmation
    When the client fetches the prompt "rensa_nyhetsbrev" with no arguments
    Then the prompt text should mention "List-Unsubscribe"
    And the prompt text should require confirmation from the user before anything is moved or deleted

  Scenario Outline: Invalid arguments are refused
    When the client fetches the prompt "svara_pa_mejl" with uid "<uid>" and mailbox "<mailbox>"
    Then the fetch should fail with the text "<fel>"

    Examples:
      | uid  | mailbox | fel           |
      | 1:*  | INBOX   | Ogiltigt UID  |
      | abc  | INBOX   | Ogiltigt UID  |
      | 42   |         | mailbox       |

  Scenario: Too many emails to summarise are refused
    When the client fetches the prompt "sammanfatta_olasta" with mailbox "INBOX" and max_antal "500"
    Then the fetch should fail with the text "max_antal"
