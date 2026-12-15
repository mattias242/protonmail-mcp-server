Feature: Tålig avkodning av rubriker i inkommande mejl
  Som en MCP-klient
  vill jag att konstigt kodade rubriker avkodas till läsbar text
  så att ett enda mejl aldrig kan stoppa läsning eller listning av inkorgen.

  Scenario: Ämne med okänd teckenkodning i ett kodat ord
    Given an email with the header line "Subject: =?x-unknown?Q?hej?="
    When I fetch the email with get_email
    Then the subject should be "hej"

  Scenario: Ämne med språktagg i det kodade ordet (RFC 2231)
    Given an email with the header line "Subject: =?utf-8*sv?Q?=C3=A5r?="
    When I fetch the email with get_email
    Then the subject should be "år"

  Scenario: Listningen överlever ett mejl med okänd teckenkodning
    Given an IMAP page with three emails where the middle one has the subject "=?x-unknown?Q?boom?="
    When the page's metadata is parsed
    Then 3 emails should be listed
    And the middle email's subject should be "boom"

  Scenario: Rå UTF-8 i rubrikerna (RFC 6532)
    Given an email with raw UTF-8 headers from "Åsa Öberg <asa@x.se>" with the subject "SV: möte"
    When I fetch the email with get_email
    Then the subject should be "SV: möte"
    And the sender should be "Åsa Öberg <asa@x.se>"
    And every field should be serialisable as JSON

  Scenario: Listningen visar rå UTF-8 i ämnet
    Given an IMAP page with three emails where the middle one has the subject "Hälsningar från Göteborg"
    When the page's metadata is parsed
    Then the middle email's subject should be "Hälsningar från Göteborg"

  Scenario: Kodade namn i To och Cc avkodas
    Given an email with the header line "To: =?utf-8?q?Gr=C3=B6n?= <g@x.se>, =?utf-8?b?w4VzYQ==?= <asa@x.se>"
    When I fetch the email with get_email
    Then the recipients should be "Grön <g@x.se>" and "Åsa <asa@x.se>"

  Scenario: Svar till en avsändare med kommatecken i det kodade namnet
    Given an email from "=?utf-8?q?=C3=96berg=2C_=C3=85sa?= <asa@x.se>" in INBOX
    When I reply to the email with reply_to_email
    Then the reply should be sent to the address "asa@x.se"
    And the recipient should be accepted by the SMTP client's address check

  Scenario: Svar på ett mejl med References i gemener bevarar trådkedjan
    Given an email with Message-ID "<m@x.se>" and the header "references: <a@x.se> <b@x.se>" in INBOX
    When I reply to the email with reply_to_email
    Then the reply's References should be "<a@x.se> <b@x.se> <m@x.se>"
