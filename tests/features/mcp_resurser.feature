Feature: Brevlådan som MCP-resurser
  Som MCP-klient (t.ex. Claude Desktop)
  vill jag kunna läsa mapplistan, en mapps status och enskilda mejl som resurser
  så att användaren kan bifoga dem till samtalet utan att modellen behöver anropa verktyg,
  med samma validering, sanering och felmeddelanden som verktygen och utan att något ändras.

  Mappnamnet i URI:n procentkodas (RFC 3986, som uriTemplate-uttrycket {mailbox}
  enligt RFC 6570): allt utom A–Z a–z 0–9 - . _ ~ kodas som UTF-8-byte, även "/".

  Scenario: Resurserna och mallarna listas
    When the client lists the resources
    Then the resource "mailboxes://" should exist
    And the resource template "mailbox://{mailbox}" should exist
    And the resource template "email://{mailbox}/{uid}" should exist

  Scenario: Mapplistan som resurs
    Given the mailbox has the folders "INBOX" and "Labels/Näs Samfällighet"
    When the client reads the resource "mailboxes://"
    Then the content should be JSON with the mailbox "Labels/Näs Samfällighet"

  Scenario Outline: En mapp med snedstreck och å, ä, ö i URI:n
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

  Scenario: Mappresursen visar högst de 20 senaste mejlen
    Given the mailbox "INBOX" has 7 emails of which 2 unread
    When the client reads the mailbox resource for "INBOX"
    Then the latest emails should have been fetched with at most 20 per page

  Scenario: Ett mejl som resurs
    Given the email with UID 42 in "Labels/Näs Samfällighet" exists
    When the client reads the email resource for UID 42 in "Labels/Näs Samfällighet"
    Then the content should be the same as get_email gives with body_format "text"
    And the content should mark the email as untrusted
    And the email should have been fetched from the mailbox "Labels/Näs Samfällighet"
    And the email should not have been marked as read

  Scenario: Mejlresursen markerar aldrig mejlet som läst i Bridge
    Given an IMAP connection where the email with UID 42 in "INBOX" exists
    When the client reads the email resource for UID 42 in "INBOX"
    Then the email should have been fetched with BODY.PEEK
    And no flags should have changed

  Scenario: Ett mejl som inte finns
    Given the email with UID 42 in "INBOX" does not exist
    When the client reads the email resource for UID 42 in "INBOX"
    Then the read should fail with the text "Inget meddelande med UID 42 i INBOX"

  Scenario: Ett ogiltigt UID i URI:n
    When the client reads the resource "email://INBOX/abc"
    Then the read should fail with the text "Ogiltigt UID"
    And Bridge should not have been called

  Scenario: Bridge går inte att nå
    Given the connection to Bridge is refused
    When the client reads the resource "mailboxes://"
    Then the read should fail with the text "Kan inte nå ProtonMail Bridge"
    And the error should not contain any stack trace

  Scenario: En mapp som inte finns
    Given the mailbox "Folders/Saknas" does not exist
    When the client reads the mailbox resource for "Folders/Saknas"
    Then the read should fail with the text "Folders/Saknas"
