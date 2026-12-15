Feature: Labels with a slash in the name
  As an MCP client
  I want to be able to reach labels that have "/" in the name
  since Bridge escapes the slash with a backslash in the mailbox name.

  Scenario: The label name is shown without IMAP escaping
    Given Bridge lists the mailbox "Labels/Neomeda\\/Kvitto\\/Faktura"
    When I list the mailboxes
    Then the mailbox "Labels/Neomeda\/Kvitto\/Faktura" should be in the list

  Scenario: A label with a slash can be sent back
    Given Bridge lists the mailbox "Labels/[Superhuman]\\/AI\\/News"
    When I list the mailboxes
    And I fetch the status of "Labels/[Superhuman]\/AI\/News"
    Then Bridge should have received the mailbox name "Labels/[Superhuman]\\/AI\\/News"

  Scenario: Every listed name can be sent back unchanged
    Given Bridge lists the mailbox "INBOX"
    And Bridge lists the mailbox "Labels/Neomeda\\/Kvitto\\/Faktura"
    And Bridge lists the mailbox "Labels/Citat \"inom\" namnet"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed
