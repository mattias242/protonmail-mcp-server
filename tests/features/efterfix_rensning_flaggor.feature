Feature: The flag emoji for England, Scotland and Wales are kept
  As a user of an LLM that reads my email
  I want the flags of England, Scotland and Wales to be shown as they look
  so that an ordinary subject is not destroyed and not flagged as suspicious.

  Scenario Outline: A flag with a tag sequence in the subject is kept and not flagged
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

  Scenario: Tag characters after a black flag that do not form a known flag are removed
    Given an email with the subject "Heja svart-flagga-med-dold-text!"
    When I fetch the email with get_email
    Then the subject should be "Heja 🏴!"
    And suspicious_content should mention tag characters
