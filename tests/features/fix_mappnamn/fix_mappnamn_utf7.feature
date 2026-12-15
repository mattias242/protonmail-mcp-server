Feature: Mappnamn med å, ä, ö och andra tecken utanför ASCII
  Som en MCP-klient
  vill jag se och använda mappnamnen som de heter i Proton
  eftersom Bridge skickar dem i modified UTF-7 (RFC 3501 §5.1.3).

  Scenario: Mappnamn med svenska tecken visas läsbart
    Given Bridge lists the mailbox "Labels/N&AOQ-s Samf&AOQ-llighet"
    When I list the mailboxes
    Then the mailbox "Labels/Näs Samfällighet" should be in the list

  Scenario: Läsbart namn kodas innan det skickas till Bridge
    When I fetch the status of "Labels/Grönvik"
    Then Bridge should have received the mailbox name "Labels/Gr&APY-nvik"

  Scenario: Et-tecken i namnet kodas som "&-"
    When I fetch the status of "Folders/R&D"
    Then Bridge should have received the mailbox name "Folders/R&-D"

  Scenario: Varje listat namn går att skicka tillbaka oförändrat
    Given Bridge lists the mailbox "INBOX"
    And Bridge lists the mailbox "Labels/Sl&AOQ-ktforskning"
    And Bridge lists the mailbox "Folders/R&-D"
    And Bridge lists the mailbox "Labels/&2D3eAA- Fest"
    And Bridge lists the mailbox "Labels/Sm&APY-r\\/Br&APY-d"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed
