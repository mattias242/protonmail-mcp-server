Feature: The mailbox as MCP resources
  As an MCP client (e.g. Claude Desktop)
  I want to be able to read the mailbox list, a mailbox's status and single emails as resources
  so that the user can attach them to the conversation without the model having to call tools,
  with the same validation, sanitising and error messages as the tools and without anything changing.

  The mailbox name in the URI is percent-encoded (RFC 3986, like the uriTemplate expression {mailbox}
  in RFC 6570): everything except A–Z a–z 0–9 - . _ ~ is encoded as UTF-8 bytes, "/" too.

  Scenario: The resources and the templates are listed
    When the client lists the resources
    Then the resource "mailboxes://" should exist
    And the resource template "mailbox://{mailbox}" should exist
    And the resource template "email://{mailbox}/{uid}" should exist

  Scenario: The mailbox list as a resource
    Given the mailbox has the folders "INBOX" and "Labels/Näs Samfällighet"
    When the client reads the resource "mailboxes://"
    Then the content should be JSON with the mailbox "Labels/Näs Samfällighet"

  Scenario Outline: A mailbox with a slash and å, ä, ö in the URI
    Given the mailbox "<mapp>" has 7 emails of which 2 unread
    When the client reads the mailbox resource for "<mapp>"
    Then the URI should be "<uri>"
    And the mailbox "<mapp>" should have been read from Bridge
    And the content should show 7 emails of which 2 unread
    And the content should list the latest emails with the mailbox "<mapp>"

    Examples:
      | mapp                    | uri                                              |
      | INBOX                   | mailbox://INBOX                                  |
      | Labels/Näs Samfällighet | mailbox://Labels%2FN%C3%A4s%20Samf%C3%A4llighet  |
      | Folders/A/B             | mailbox://Folders%2FA%2FB                        |

  Scenario: The mailbox resource shows at most the 20 latest emails
    Given the mailbox "INBOX" has 7 emails of which 2 unread
    When the client reads the mailbox resource for "INBOX"
    Then the latest emails should have been fetched with at most 20 per page

  Scenario: An email as a resource
    Given the email with UID 42 in "Labels/Näs Samfällighet" exists
    When the client reads the email resource for UID 42 in "Labels/Näs Samfällighet"
    Then the content should be the same as get_email gives with body_format "text"
    And the content should mark the email as untrusted
    And the email should have been fetched from the mailbox "Labels/Näs Samfällighet"
    And the email should not have been marked as read

  Scenario: The email resource never marks the email as read in Bridge
    Given an IMAP connection where the email with UID 42 in "INBOX" exists
    When the client reads the email resource for UID 42 in "INBOX"
    Then the email should have been fetched with BODY.PEEK
    And no flags should have changed

  Scenario: An email that does not exist
    Given the email with UID 42 in "INBOX" does not exist
    When the client reads the email resource for UID 42 in "INBOX"
    Then the read should fail with the text "Inget meddelande med UID 42 i INBOX"

  Scenario: An invalid UID in the URI
    When the client reads the resource "email://INBOX/abc"
    Then the read should fail with the text "Ogiltigt UID"
    And Bridge should not have been called

  Scenario: Bridge cannot be reached
    Given the connection to Bridge is refused
    When the client reads the resource "mailboxes://"
    Then the read should fail with the text "Kan inte nå ProtonMail Bridge"
    And the error should not contain any stack trace

  Scenario: A mailbox that does not exist
    Given the mailbox "Folders/Saknas" does not exist
    When the client reads the mailbox resource for "Folders/Saknas"
    Then the read should fail with the text "Folders/Saknas"
