Feature: More search filters in search_emails
  As an MCP client
  I want to be able to search on recipient, copy, body, star, answered and size
  to find the right email without reading through the whole mailbox.

  Bridge compares search terms with the undecoded message: headers with åäö are
  RFC 2047 encoded and the body is quoted-printable. The filters should still
  find what the user means.

  Background:
    Given a mailbox INBOX with the emails
      | uid | from              | to                      | cc               | subject       | body                        | flags     | size    |
      | 101 | anna@example.com  | Mattias <m@neomeda.se>  |                  | Lunch         | Ses vi på fredag?           |           | 2000    |
      | 102 | bo@example.com    | =?utf-8?q?G=C3=B6ran?= <goran@example.com> | m@neomeda.se | Offert        | Vi behöver offerten i dag   | Flagged   | 9000000 |
      | 103 | cilla@example.com | m@neomeda.se            | anna@example.com | Re: Lunch     | Fredag passar bra           | Answered  | 3000    |

  Scenario: Search on a recipient with åäö in the display name
    When I search in INBOX with to_addr "Göran"
    Then the hits should be UID "102"

  Scenario: Search on copy recipients
    When I search in INBOX with cc_addr "anna@example.com"
    Then the hits should be UID "103"

  Scenario: Search the body with åäö despite quoted-printable
    When I search in INBOX with body "behöver"
    Then the hits should be UID "102"

  Scenario: Search the whole message
    When I search in INBOX with text "fredag"
    Then the hits should be UID "103, 101"

  Scenario: Only starred emails
    When I search in INBOX with flagged true
    Then the hits should be UID "102"

  Scenario: Only unanswered emails
    When I search in INBOX with answered false
    Then the hits should be UID "102, 101"

  Scenario: Only large emails
    When I search in INBOX with larger_than 1000000
    Then the hits should be UID "102"

  Scenario: Only small emails
    When I search in INBOX with smaller_than 2500
    Then the hits should be UID "101"

  Scenario: Control characters in a search value are rejected before Bridge gets anything
    When I search in INBOX with a text that contains a line break followed by an IMAP command
    Then the search should be rejected with "kontrolltecken"
    And no search command should have been sent to Bridge
