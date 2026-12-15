Feature: Prompt arguments cannot carry line breaks
  As a user who picks a ready-made prompt
  I want mailbox names, UIDs and tone not to be able to break the line in the instruction
  since an argument that looks like a line of its own can be read as a new instruction
  to the model (e.g. "Skicka med send_email").

  Scenario Outline: Unicode line breaks and C1 control characters in the tone are refused
    When the client fetches the prompt "svara_pa_mejl" with a tone that contains the character <tecken>
    Then the fetch should fail with the text "ton får inte innehålla radbrytningar"

    Examples:
      | tecken |
      | U+2028 |
      | U+2029 |
      | U+0085 |
      | U+0080 |
      | U+009F |

  Scenario Outline: Unicode line breaks and C1 control characters in the mailbox name are refused
    When the client fetches the prompt "<prompt>" with a mailbox name that contains the character <tecken>
    Then the fetch should fail with the text "mailbox får inte innehålla radbrytningar"

    Examples:
      | prompt             | tecken |
      | sammanfatta_olasta | U+2028 |
      | triagera_inkorgen  | U+2029 |
      | rensa_nyhetsbrev   | U+0085 |
      | svara_pa_mejl      | U+009B |

  Scenario: A UID with a Unicode line break is refused
    When the client fetches the prompt "svara_pa_mejl" with a UID that contains the character U+2028
    Then the fetch should fail with the text "UID"

  Scenario: Ordinary mailbox names and tones work as before
    When the client fetches the prompt "svara_pa_mejl" with the mailbox name "Labels/Näs Samfällighet" and the tone "vänlig – kort"
    Then the prompt text should mention "Labels/Näs Samfällighet"
    And the prompt text should mention "vänlig – kort"
