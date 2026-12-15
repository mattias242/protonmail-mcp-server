Feature: Robust decoding of headers in incoming email
  As an MCP client
  I want oddly encoded headers to be decoded to readable text
  so that a single email can never stop the reading or listing of the inbox.

  Scenario: A subject with an unknown character encoding in an encoded word
    Given an email with the header line "Subject: =?x-unknown?Q?hej?="
    When I fetch the email with get_email
    Then the subject should be "hej"

  Scenario: A subject with a language tag in the encoded word (RFC 2231)
    Given an email with the header line "Subject: =?utf-8*sv?Q?=C3=A5r?="
    When I fetch the email with get_email
    Then the subject should be "år"

  Scenario: The listing survives an email with an unknown character encoding
    Given an IMAP page with three emails where the middle one has the subject "=?x-unknown?Q?boom?="
    When the page's metadata is parsed
    Then 3 emails should be listed
    And the middle email's subject should be "boom"

  Scenario: Raw UTF-8 in the headers (RFC 6532)
    Given an email with raw UTF-8 headers from "Åsa Öberg <asa@x.se>" with the subject "SV: möte"
    When I fetch the email with get_email
    Then the subject should be "SV: möte"
    And the sender should be "Åsa Öberg <asa@x.se>"
    And every field should be serialisable as JSON

  Scenario: The listing shows raw UTF-8 in the subject
    Given an IMAP page with three emails where the middle one has the subject "Hälsningar från Göteborg"
    When the page's metadata is parsed
    Then the middle email's subject should be "Hälsningar från Göteborg"

  Scenario: Encoded names in To and Cc are decoded
    Given an email with the header line "To: =?utf-8?q?Gr=C3=B6n?= <g@x.se>, =?utf-8?b?w4VzYQ==?= <asa@x.se>"
    When I fetch the email with get_email
    Then the recipients should be "Grön <g@x.se>" and "Åsa <asa@x.se>"

  Scenario: A reply to a sender with a comma in the encoded name
    Given an email from "=?utf-8?q?=C3=96berg=2C_=C3=85sa?= <asa@x.se>" in INBOX
    When I reply to the email with reply_to_email
    Then the reply should be sent to the address "asa@x.se"
    And the recipient should be accepted by the SMTP client's address check

  Scenario: A reply to an email with References in lower case keeps the thread chain
    Given an email with Message-ID "<m@x.se>" and the header "references: <a@x.se> <b@x.se>" in INBOX
    When I reply to the email with reply_to_email
    Then the reply's References should be "<a@x.se> <b@x.se> <m@x.se>"
