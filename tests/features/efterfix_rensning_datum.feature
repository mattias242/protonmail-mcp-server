Feature: date_iso follows RFC 5322 for years and time zones
  As a user of an LLM that reads my email
  I want date_iso never to make up a year or a time zone
  so that the model does not compare dates that are off by several hours or a hundred years.

  Scenario Outline: Dates are parsed according to RFC 5322
    Given an email with the date "<datum>"
    When I fetch the email with get_email
    Then date_iso should be "<iso>"

    Examples:
      | datum                              | iso                       |
      | Tue, 14 Oct 50 21:45:00 +0200      | 1950-10-14T21:45:00+02:00 |
      | Tue, 14 Oct 68 21:45:00 +0200      | 1968-10-14T21:45:00+02:00 |
      | Tue, 14 Oct 49 21:45:00 +0200      | 2049-10-14T21:45:00+02:00 |
      | Tue, 14 Oct 126 21:45:00 +0200     | 2026-10-14T21:45:00+02:00 |
      | Tue, 14 Oct 2026 21:45:52 CEST     | 2026-10-14T21:45:52       |
      | Tue, 14 Oct 2026 21:45:52          | 2026-10-14T21:45:52       |
      | Tue, 14 Oct 2026 21:45:52 -0000    | 2026-10-14T21:45:52+00:00 |
      | Tue, 14 Oct 2026 21:45:00 +02      | 2026-10-14T21:45:00+02:00 |
      | Thu, 31 Dec 2026 23:59:60 +0000    | 2026-12-31T23:59:59+00:00 |
