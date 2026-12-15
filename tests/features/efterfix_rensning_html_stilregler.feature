Feature: Enkla regler i <style> som gömmer text tolkas
  Som användare av en LLM som läser min e-post
  vill jag att text som en klassregel i mejlets <style> gömmer inte heller når modellen
  så att en avsändare inte kan gömma instruktioner med .x{display:none}.

  Scenario: En klassregel med display:none gömmer elementet
    Given an HTML email with the content '<style>.pre{display:none !important}</style><p>Hej</p><div class="pre">SECRET</div>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"

  Scenario: En regel inuti @media tolkas inte
    Given an HTML email with the content '<style>@media (max-width:600px){.m{display:none}}</style><p class="m">Hej</p>'
    When I fetch the email as text with get_email
    Then the body should be "Hej"
