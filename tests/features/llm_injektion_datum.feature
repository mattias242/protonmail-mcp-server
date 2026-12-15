Feature: The date in ISO 8601 next to the raw date
  As a user of an LLM that reads my email
  I want every email to have the date in ISO 8601
  so that the model can compare and sort dates without parsing the RFC 5322 format.

  Scenario Outline: get_email gives date_iso
    Given an email with the date "<datum>"
    When I fetch the email with get_email
    Then date_iso should be "<iso>"

    Examples:
      | datum                                  | iso                       |
      | Tue, 14 Oct 2026 21:45:52 +0200        | 2026-10-14T21:45:52+02:00 |
      | Tue, 14 Oct 2026 21:45:52 +0200 (CEST) | 2026-10-14T21:45:52+02:00 |
      | 14 Oct 2026 19:45:52 GMT               | 2026-10-14T19:45:52+00:00 |
      | Tue, 14 Oct 2026 19:45:52 -0000        | 2026-10-14T19:45:52+00:00 |
      | Wed, 1 Jan 26 08:00:00 -0500           | 2026-01-01T08:00:00-05:00 |

  Scenario: A date that cannot be parsed gives null
    Given an email with the date "imorgon någon gång"
    When I fetch the email with get_email
    Then date_iso should be null
    And the raw date should be "imorgon någon gång"

  Scenario: The listing gives date_iso
    Given an IMAP page with an email dated "Tue, 14 Oct 2026 21:45:52 +0200"
    When the page's metadata is parsed
    Then the listing's date_iso should be "2026-10-14T21:45:52+02:00"
