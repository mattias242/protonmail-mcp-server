Feature: Flaggemojin för England, Skottland och Wales bevaras
  Som användare av en LLM som läser min e-post
  vill jag att flaggorna för England, Skottland och Wales visas som de ser ut
  så att ett vanligt ämne inte förstörs och inte flaggas som misstänkt.

  Scenario Outline: En flagga med taggsekvens i ämnet behålls och flaggas inte
    Given an email with the subject "Heja <flagga>!"
    When I fetch the email with get_email
    Then the subject should be "Heja <flagga>!"
    And suspicious_content should be empty
    And sanitized should not mention the subject

    Examples:
      | flagga    |
      | england   |
      | skottland |
      | wales     |

  Scenario: Taggtecken efter en svart flagga som inte bildar en känd flagga tas bort
    Given an email with the subject "Heja svart-flagga-med-dold-text!"
    When I fetch the email with get_email
    Then the subject should be "Heja 🏴!"
    And suspicious_content should mention tag characters
