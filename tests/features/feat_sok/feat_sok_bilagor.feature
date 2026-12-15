Feature: Search for emails with or without attachments
  As an MCP client
  I want to be able to filter on whether an email has attachments
  to find contracts, receipts and other files.

  Bridge builds emails with attachments as multipart and marks the attachments with
  Content-Disposition: attachment. Inline images, e.g. a logo
  in the signature, are not attachments.

  Background:
    Given a mailbox INBOX with the emails
      | uid | from             | subject        | content_type    | parts               |
      | 201 | a@example.com    | Hyresavtal     | multipart/mixed | text, attachment    |
      | 202 | b@example.com    | Nyhetsbrev     | multipart/mixed | text, inline-bild   |
      | 203 | c@example.com    | Hej            | text/html       | text                |

  Scenario: Only emails with attachments
    When I search in INBOX with has_attachment true
    Then the hits should be UID "201"

  Scenario: Only emails without attachments
    When I search in INBOX with has_attachment false
    Then the hits should be UID "203, 202"
