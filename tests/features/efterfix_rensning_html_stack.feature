Feature: Hidden HTML is interpreted as in a browser
  As a user of an LLM that reads my email
  I want the model to see the same text that I see in the email client
  so that a sender can neither hide text from me that the model reads
  nor hide visible text from the model.

  Scenario Outline: An unclosed hidden element ends when its parent is closed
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

  Scenario Outline: A self-closing non-void element hides what follows
    Given an HTML email with the content '<html>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"

    Examples:
      | html                                                       |
      | <p>Hej</p><div style="display:none"/>SECRET</div>          |
      | <p>Hej</p><span style="font-size:0"/>SECRET</span>         |

  Scenario Outline: Deep nesting does not hide a hiding style
    Given an HTML email with <antal> nested styled elements around an element with the style "<stil>" that contains "SECRET"
    When I fetch the email as text with get_email
    Then the body should not contain "SECRET"

    Examples:
      | antal | stil              |
      | 40    | font-size:0       |
      | 40    | visibility:hidden |
      | 500   | font-size:0       |
