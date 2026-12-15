Feature: After the review — headers, addresses and HTML text in incoming email
  As an MCP client
  I want even malicious or unusual emails to be parsed quickly and correctly
  so that a single email never locks the server or sends a reply to the wrong address.

  Scenario: A giant subject with unterminated encoded words does not lock the server
    Given an IMAP page with an email whose subject is 200 folded lines with "=?a?q?x" without an ending
    When the page's metadata is parsed and the time is measured
    Then it should take under 1 second
    And the subject should start with "=?a?q?x=?a?q?x"

  Scenario Outline: Ordinary encoded subjects are decoded as before
    Given an email with the header line "Subject: <rubrik>"
    When I fetch the email with get_email
    Then the subject should be "<ämne>"

    Examples:
      | rubrik                                             | ämne        |
      | =?utf-8?q?R=C3=A4ksm=C3=B6rg=C3=A5s?=              | Räksmörgås  |
      | =?UTF-8?B?w6XDpMO2?=                               | åäö         |
      | =?utf-8?q?Kommer_du=3F?=                           | Kommer du?  |
      | =?utf-8?q?Kommer_du??=                             | Kommer du?  |
      | =?iso-8859-1?q?f=F6r?= =?iso-8859-1?q?_dig?=       | för dig     |
      | Re: =?utf-8?q?m=C3=B6te?= idag                     | Re: möte idag |

  Scenario: Spaces in a quoted local part belong to the address
    Given an email with the header line 'To: Anna <"anna svensson"@x.se>'
    When I fetch the email with get_email
    Then the recipient's address should be '"anna svensson"@x.se'
    And the recipient should be shown as 'Anna <"anna svensson"@x.se>'

  Scenario: Spaces outside quotes are removed from the address
    Given an email with the header line 'To: Anna <anna. svensson@x.se>'
    When I fetch the email with get_email
    Then the recipient's address should be 'anna.svensson@x.se'

  Scenario: An HTML email where head is never closed and body is missing
    Given an HTML email with the content '<html><head><meta charset="utf-8"><p>Hej Mattias</p></html>'
    When I fetch the email as text with get_email
    Then the body should be 'Hej Mattias'

  Scenario: Title and styles in an unclosed head are not shown
    Given an HTML email with the content '<head><title>Nyhetsbrev</title><style>p{}</style><div>Innehåll</div>'
    When I fetch the email as text with get_email
    Then the body should be 'Innehåll'

  Scenario: A body marked utf-16 but without a BOM does not become mojibake
    Given an email labelled "utf-16" with the body "hej då!" encoded as utf-8
    When I fetch the email as text with get_email
    Then the body should be 'hej då!'
