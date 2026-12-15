Feature: Mailbox names with å, ä, ö and other characters outside ASCII
  As an MCP client
  I want to see and use the mailbox names as they are called in Proton
  since Bridge sends them in modified UTF-7 (RFC 3501 §5.1.3).

  Scenario: Mailbox names with Swedish characters are shown readably
    Given Bridge lists the mailbox "Labels/N&AOQ-s Samf&AOQ-llighet"
    When I list the mailboxes
    Then the mailbox "Labels/Näs Samfällighet" should be in the list

  Scenario: A readable name is encoded before it is sent to Bridge
    When I fetch the status of "Labels/Grönvik"
    Then Bridge should have received the mailbox name "Labels/Gr&APY-nvik"

  Scenario: An ampersand in the name is encoded as "&-"
    When I fetch the status of "Folders/R&D"
    Then Bridge should have received the mailbox name "Folders/R&-D"

  Scenario: Every listed name can be sent back unchanged
    Given Bridge lists the mailbox "INBOX"
    And Bridge lists the mailbox "Labels/Sl&AOQ-ktforskning"
    And Bridge lists the mailbox "Folders/R&-D"
    And Bridge lists the mailbox "Labels/&2D3eAA- Fest"
    And Bridge lists the mailbox "Labels/Sm&APY-r\\/Br&APY-d"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed
