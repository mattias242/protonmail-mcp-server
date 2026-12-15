Feature: Simple rules in <style> that hide text are interpreted
  As a user of an LLM that reads my email
  I want text that a class rule in the email's <style> hides not to reach the model either
  so that a sender cannot hide instructions with .x{display:none}.

  Scenario: A class rule with display:none hides the element
    Given an HTML email with the content '<style>.pre{display:none !important}</style><p>Hej</p><div class="pre">SECRET</div>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"

  Scenario: A rule inside @media is not interpreted
    Given an HTML email with the content '<style>@media (max-width:600px){.m{display:none}}</style><p class="m">Hej</p>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"
