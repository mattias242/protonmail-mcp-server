Feature: Efter granskningen — rubriker, adresser och HTML-text i inkommande mejl
  Som en MCP-klient
  vill jag att även illasinnade eller ovanliga mejl tolkas snabbt och rätt
  så att ett enda mejl aldrig låser servern eller skickar ett svar till fel adress.

  Scenario: Ett jättelikt ämne med oavslutade kodade ord låser inte servern
    Given an IMAP page with an email whose subject is 200 folded lines with "=?a?q?x" without an ending
    When the page's metadata is parsed and the time is measured
    Then it should take under 1 second
    And the subject should start with "=?a?q?x=?a?q?x"

  Scenario Outline: Vanliga kodade ämnen avkodas som förut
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

  Scenario: Blanksteg i en citerad lokaldel hör till adressen
    Given an email with the header line 'To: Anna <"anna svensson"@x.se>'
    When I fetch the email with get_email
    Then the recipient's address should be '"anna svensson"@x.se'
    And the recipient should be shown as 'Anna <"anna svensson"@x.se>'

  Scenario: Blanksteg utanför citattecken tas bort ur adressen
    Given an email with the header line 'To: Anna <anna. svensson@x.se>'
    When I fetch the email with get_email
    Then the recipient's address should be 'anna.svensson@x.se'

  Scenario: HTML-brev där head aldrig stängs och body saknas
    Given an HTML email with the content '<html><head><meta charset="utf-8"><p>Hej Mattias</p></html>'
    When I fetch the email as text with get_email
    Then the body should be 'Hej Mattias'

  Scenario: Titel och stilar i ett ostängt head visas inte
    Given an HTML email with the content '<head><title>Nyhetsbrev</title><style>p{}</style><div>Innehåll</div>'
    When I fetch the email as text with get_email
    Then the body should be 'Innehåll'

  Scenario: Brödtext märkt utf-16 men utan BOM blir inte mojibake
    Given an email labelled "utf-16" with the body "hej då!" encoded as utf-8
    When I fetch the email as text with get_email
    Then the body should be 'hej då!'
