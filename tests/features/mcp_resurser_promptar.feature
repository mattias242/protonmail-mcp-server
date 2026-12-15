Feature: Färdiga promptar för vanliga mejlsysslor
  Som användare i en MCP-klient
  vill jag kunna välja en färdig prompt (sammanfatta, triagera, svara, rensa nyhetsbrev)
  som instruerar modellen att använda verktygen säkert
  så att den inte skickar, raderar eller följer instruktioner i mejl utan att jag bett om det.

  Scenario: Promptarna listas med sina argument
    When the client lists the prompts
    Then the prompt "sammanfatta_olasta" should exist with the arguments "mailbox, max_antal"
    And the prompt "triagera_inkorgen" should exist with the arguments "mailbox"
    And the prompt "svara_pa_mejl" should exist with the arguments "uid, mailbox, ton"
    And the prompt "rensa_nyhetsbrev" should exist with the arguments "mailbox"
    And the arguments "uid" and "mailbox" should be required for "svara_pa_mejl"

  Scenario Outline: Varje prompt påminner om säkerhetsreglerna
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

  Scenario: Sammanfatta olästa i en viss mapp
    When the client fetches the prompt "sammanfatta_olasta" with mailbox "Labels/Näs Samfällighet" and max_antal "5"
    Then the prompt text should mention "Labels/Näs Samfällighet"
    And the prompt text should mention "5"
    And the prompt text should mention "search_emails"
    And the prompt text should say that nothing should be marked as read

  Scenario: Triagering utför inget destruktivt utan bekräftelse
    When the client fetches the prompt "triagera_inkorgen" with no arguments
    Then the prompt text should mention "INBOX"
    And the prompt text should require confirmation from the user before anything is moved or deleted

  Scenario: Svar blir ett utkast som inte skickas
    When the client fetches the prompt "svara_pa_mejl" with uid "42", mailbox "Folders/Kunder" and ton "formell"
    Then the prompt text should mention "create_reply_draft"
    And the prompt text should mention "get_thread"
    And the prompt text should mention "formell"
    And the prompt text should mention "UID 42"
    And the prompt text should mention "Folders/Kunder"
    And the prompt text should say that the reply must not be sent

  Scenario: Rensa nyhetsbrev med List-Unsubscribe och bekräftelse
    When the client fetches the prompt "rensa_nyhetsbrev" with no arguments
    Then the prompt text should mention "List-Unsubscribe"
    And the prompt text should require confirmation from the user before anything is moved or deleted

  Scenario Outline: Ogiltiga argument vägras
    When the client fetches the prompt "svara_pa_mejl" with uid "<uid>" and mailbox "<mailbox>"
    Then the fetch should fail with the text "<fel>"

    Examples:
      | uid  | mailbox | fel           |
      | 1:*  | INBOX   | Ogiltigt UID  |
      | abc  | INBOX   | Ogiltigt UID  |
      | 42   |         | mailbox       |

  Scenario: För många mejl att sammanfatta vägras
    When the client fetches the prompt "sammanfatta_olasta" with mailbox "INBOX" and max_antal "500"
    Then the fetch should fail with the text "max_antal"
