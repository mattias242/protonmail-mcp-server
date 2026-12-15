Feature: Gömd HTML tolkas som i en webbläsare
  Som användare av en LLM som läser min e-post
  vill jag att modellen ser samma text som jag ser i e-postklienten
  så att en avsändare varken kan gömma text för mig som modellen läser
  eller gömma synlig text för modellen.

  Scenario Outline: Ett ostängt gömt element slutar när dess förälder stängs
    Given an HTML email with the content '<html>'
    When I fetch the email as text with get_email
    Then the body should contain "SYNLIG"
    And the body should not contain "gomd"

    Examples:
      | html                                                               |
      | <div><span style="font-size:0">gomd</div>SYNLIG                    |
      | <div><p style="display:none">gomd</div>SYNLIG                      |
      | <table><tr><td style="display:none">gomd</table><p>SYNLIG</p>      |
      | <div><span style="visibility:hidden">gomd<b>mer gomd</div>SYNLIG   |

  Scenario Outline: Ett självstängande icke-tomt element gömmer det som följer
    Given an HTML email with the content '<html>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"

    Examples:
      | html                                                       |
      | <p>Hej</p><div style="display:none"/>SECRET</div>          |
      | <p>Hej</p><span style="font-size:0"/>SECRET</span>         |

  Scenario Outline: Djup nästling döljer inte en gömmande stil
    Given an HTML email with <antal> nested styled elements around an element with the style "<stil>" that contains "SECRET"
    When I fetch the email as text with get_email
    Then the body should not contain "SECRET"

    Examples:
      | antal | stil              |
      | 40    | font-size:0       |
      | 40    | visibility:hidden |
      | 500   | font-size:0       |
