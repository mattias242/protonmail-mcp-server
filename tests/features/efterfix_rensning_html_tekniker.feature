Feature: More ways of hiding text in HTML are caught
  As a user of an LLM that reads my email
  I want text that the email client does not show (transparent, tiny, off screen,
  clipped or in the same colour as the background) not to reach the model either
  so that a sender cannot hide instructions in an ordinary-looking email.

  Scenario Outline: Hidden text does not reach the body
    Given an HTML email with the content '<p>Hej</p><inner>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"
    And hidden_html should count at least 1 hidden element

    Examples:
      | inner                                                                                     |
      | <span style="color:transparent">SECRET</span>                                             |
      | <span style="color:rgba(0,0,0,0)">SECRET</span>                                           |
      | <span style="font-size:1px">SECRET</span>                                                 |
      | <span style="font:0/0 a">SECRET</span>                                                    |
      | <span style="opacity:0.01">SECRET</span>                                                  |
      | <div style="position:absolute;left:-9999px">SECRET</div>                                  |
      | <div style="text-indent:-9999px;overflow:hidden">SECRET</div>                             |
      | <div style="position:absolute;clip:rect(0,0,0,0)">SECRET</div>                            |
      | <div style="width:0;overflow:hidden">SECRET</div>                                         |
      | <div style="background:#ffffff"><font color="#ffffff">SECRET</font></div>                 |
      | <div style="background:#000"><span style="color:#000">SECRET</span></div>                 |

  Scenario: White text on a coloured button is visible
    Given an HTML email with the content '<td bgcolor="#0057b8"><a style="color:#fff">Läs mer</a></td>'
    When I fetch the email as text with get_email
    Then the body should be "Läs mer"
