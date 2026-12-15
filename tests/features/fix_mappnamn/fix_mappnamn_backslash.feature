Feature: Etiketter med snedstreck i namnet
  Som en MCP-klient
  vill jag kunna nå etiketter som har "/" i namnet
  eftersom Bridge escapar snedstrecket med ett backslash i mappnamnet.

  Scenario: Etikettnamnet visas utan IMAP-escapning
    Given Bridge lists the mailbox "Labels/Neomeda\\/Kvitto\\/Faktura"
    When I list the mailboxes
    Then the mailbox "Labels/Neomeda\/Kvitto\/Faktura" should be in the list

  Scenario: Etikett med snedstreck går att skicka tillbaka
    Given Bridge lists the mailbox "Labels/[Superhuman]\\/AI\\/News"
    When I list the mailboxes
    And I fetch the status of "Labels/[Superhuman]\/AI\/News"
    Then Bridge should have received the mailbox name "Labels/[Superhuman]\\/AI\\/News"

  Scenario: Varje listat namn går att skicka tillbaka oförändrat
    Given Bridge lists the mailbox "INBOX"
    And Bridge lists the mailbox "Labels/Neomeda\\/Kvitto\\/Faktura"
    And Bridge lists the mailbox "Labels/Citat \"inom\" namnet"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed
