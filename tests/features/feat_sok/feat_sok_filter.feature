Feature: Fler sökfilter i search_emails
  Som en MCP-klient
  vill jag kunna söka på mottagare, kopia, brödtext, stjärna, besvarad och storlek
  för att hitta rätt mejl utan att läsa igenom hela mappen.

  Bridge jämför sökord mot det okodade meddelandet: headers med åäö är
  RFC 2047-kodade och brödtexten är quoted-printable. Filtren ska ändå
  hitta det användaren menar.

  Background:
    Given a mailbox INBOX with the emails
      | uid | from              | to                      | cc               | subject       | body                        | flags     | size    |
      | 101 | anna@example.com  | Mattias <m@neomeda.se>  |                  | Lunch         | Ses vi på fredag?           |           | 2000    |
      | 102 | bo@example.com    | =?utf-8?q?G=C3=B6ran?= <goran@example.com> | m@neomeda.se | Offert        | Vi behöver offerten i dag   | Flagged   | 9000000 |
      | 103 | cilla@example.com | m@neomeda.se            | anna@example.com | Re: Lunch     | Fredag passar bra           | Answered  | 3000    |

  Scenario: Söka på mottagare med åäö i visningsnamnet
    When I search in INBOX with to_addr "Göran"
    Then the hits should be UID "102"

  Scenario: Söka på kopiemottagare
    When I search in INBOX with cc_addr "anna@example.com"
    Then the hits should be UID "103"

  Scenario: Söka i brödtexten med åäö trots quoted-printable
    When I search in INBOX with body "behöver"
    Then the hits should be UID "102"

  Scenario: Söka i hela meddelandet
    When I search in INBOX with text "fredag"
    Then the hits should be UID "103, 101"

  Scenario: Bara stjärnmärkta mejl
    When I search in INBOX with flagged true
    Then the hits should be UID "102"

  Scenario: Bara obesvarade mejl
    When I search in INBOX with answered false
    Then the hits should be UID "102, 101"

  Scenario: Bara stora mejl
    When I search in INBOX with larger_than 1000000
    Then the hits should be UID "102"

  Scenario: Bara små mejl
    When I search in INBOX with smaller_than 2500
    Then the hits should be UID "101"

  Scenario: Kontrolltecken i ett sökvärde avvisas innan Bridge får något
    When I search in INBOX with a text that contains a line break followed by an IMAP command
    Then the search should be rejected with "kontrolltecken"
    And no search command should have been sent to Bridge
