Feature: Inline styles are interpreted as in a browser
  As a user of an LLM that reads my email
  I want duplicate declarations and CSS comments to be interpreted as the email client does
  so that text hidden from me is also hidden from the model, and visible text is visible.

  Scenario Outline: A hiding style that only a browser understands
    Given an HTML email with "Hej" and an element with the style "<stil>" that contains "SECRET"
    When I fetch the email as text with get_email
    Then the body should be "Hej"

    Examples:
      | stil                                  |
      | font-size:14px;font-size:0            |
      | visibility:visible;visibility:hidden  |
      | opacity:1;opacity:0                   |
      | display:/**/none                      |

  Scenario: Visible text is not hidden by an earlier declaration
    Given an HTML email with "Hej" and an element with the style "font-size:0;font-size:14px" that contains "SYNLIG"
    When I fetch the email as text with get_email
    Then the body should be "Hej\n\nSYNLIG"
