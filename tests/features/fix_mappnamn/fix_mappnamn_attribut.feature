Feature: The mailboxes' type, selectability and special-use
  As an MCP client
  I want to know which mailboxes are system folders, folders, labels or containers
  and which can be opened
  so as not to read a container as if it were an empty mailbox.

  Scenario: System folders get the type system and their special-use
    Given Bridge lists the mailbox "INBOX" with the attributes "\Noinferiors \Unmarked"
    And Bridge lists the mailbox "Drafts" with the attributes "\Drafts \Noinferiors \Unmarked"
    And Bridge lists the mailbox "Starred" with the attributes "\Flagged \Noinferiors \Unmarked"
    And Bridge lists the mailbox "All Mail" with the attributes "\All \Noinferiors \Unmarked"
    And Bridge lists the mailbox "Spam" with the attributes "\Junk \Noinferiors \Unmarked"
    When I list the mailboxes
    Then the mailbox "INBOX" should be of the type "system"
    And the mailbox "INBOX" should lack special-use
    And the mailbox "Drafts" should be of the type "system"
    And the mailbox "Drafts" should have special-use "\Drafts"
    And the mailbox "Starred" should have special-use "\Flagged"
    And the mailbox "All Mail" should have special-use "\All"
    And the mailbox "Spam" should have special-use "\Junk"
    And all these mailboxes should be selectable

  Scenario: Folders and Labels are containers that cannot be selected
    Given Bridge lists the mailbox "Folders" with the attributes "\Noselect \Unmarked"
    And Bridge lists the mailbox "Labels" with the attributes "\Noselect \Unmarked"
    When I list the mailboxes
    Then the mailbox "Folders" should be of the type "container"
    And the mailbox "Folders" should not be selectable
    And the mailbox "Labels" should be of the type "container"
    And the mailbox "Labels" should not be selectable

  Scenario: A pseudo-parent of a label with a slash is a container
    Given Bridge lists the mailbox "Labels/Neomeda\\" with the attributes "\Noselect"
    And Bridge lists the mailbox "Labels/Neomeda\\/Kvitto\\/Faktura" with the attributes "\Unmarked"
    When I list the mailboxes
    Then the mailbox "Labels/Neomeda\" should be of the type "container"
    And the mailbox "Labels/Neomeda\" should not be selectable
    And the mailbox "Labels/Neomeda\/Kvitto\/Faktura" should be of the type "label"

  Scenario: Your own folders and labels
    Given Bridge lists the mailbox "Folders/Jobb" with the attributes "\Marked"
    And Bridge lists the mailbox "Labels/N&AOQ-s Samf&AOQ-llighet" with the attributes "\Unmarked"
    When I list the mailboxes
    Then the mailbox "Folders/Jobb" should be of the type "folder"
    And the mailbox "Labels/Näs Samfällighet" should be of the type "label"
    And all these mailboxes should be selectable
