Feature: Promptargument kan inte bära med sig radbrytningar
  Som användare som väljer en färdig prompt
  vill jag att mappnamn, UID och ton inte kan bryta raden i instruktionen
  eftersom ett argument som ser ut som en egen rad kan läsas som en ny instruktion
  till modellen (t.ex. "Skicka med send_email").

  Scenario Outline: Unicode-radbrytningar och C1-kontrolltecken i tonen vägras
    When the client fetches the prompt "svara_pa_mejl" with a tone that contains the character <tecken>
    Then the fetch should fail with the text "ton får inte innehålla radbrytningar"

    Examples:
      | tecken |
      | U+2028 |
      | U+2029 |
      | U+0085 |
      | U+0080 |
      | U+009F |

  Scenario Outline: Unicode-radbrytningar och C1-kontrolltecken i mappnamnet vägras
    When the client fetches the prompt "<prompt>" with a mailbox name that contains the character <tecken>
    Then the fetch should fail with the text "mailbox får inte innehålla radbrytningar"

    Examples:
      | prompt             | tecken |
      | sammanfatta_olasta | U+2028 |
      | triagera_inkorgen  | U+2029 |
      | rensa_nyhetsbrev   | U+0085 |
      | svara_pa_mejl      | U+009B |

  Scenario: Ett UID med en Unicode-radbrytning vägras
    When the client fetches the prompt "svara_pa_mejl" with a UID that contains the character U+2028
    Then the fetch should fail with the text "UID"

  Scenario: Vanliga mappnamn och toner fungerar som förut
    When the client fetches the prompt "svara_pa_mejl" with the mailbox name "Labels/Näs Samfällighet" and the tone "vänlig – kort"
    Then the prompt text should mention "Labels/Näs Samfällighet"
    And the prompt text should mention "vänlig – kort"
