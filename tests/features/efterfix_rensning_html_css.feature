Feature: Inline-stilar tolkas som i en webbläsare
  Som användare av en LLM som läser min e-post
  vill jag att dubbla deklarationer och CSS-kommentarer tolkas som e-postklienten gör
  så att text som är gömd för mig också är gömd för modellen, och synlig text syns.

  Scenario Outline: Gömmande stil som bara en webbläsare förstår
    Given an HTML email with "Hej" and an element with the style "<stil>" that contains "SECRET"
    When I fetch the email as text with get_email
    Then the body should be "Hej"

    Examples:
      | stil                                  |
      | font-size:14px;font-size:0            |
      | visibility:visible;visibility:hidden  |
      | opacity:1;opacity:0                   |
      | display:/**/none                      |

  Scenario: Synlig text göms inte av en tidigare deklaration
    Given an HTML email with "Hej" and an element with the style "font-size:0;font-size:14px" that contains "SYNLIG"
    When I fetch the email as text with get_email
    Then the body should be "Hej\n\nSYNLIG"
