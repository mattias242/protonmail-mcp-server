Feature: Serverfel vid sökning syns som fel
  Som en MCP-klient
  vill jag få serverns felmeddelande när en sökning misslyckas
  i stället för en tom lista som ser ut som "inga träffar".

  Scenario: Servern avvisar sökkommandot
    Given the server answers "BAD" with the text "[Error offset=35]: expected - after year" to SEARCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "expected - after year"

  Scenario: Servern vägrar sökningen
    Given the server answers "NO" with the text "mailbox is busy" to SEARCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "mailbox is busy"

  Scenario: Servern vägrar hämta metadata för träffarna
    Given SEARCH matches emails 1 and 2
    And the server answers "NO" with the text "fetch failed" to FETCH
    When I search for unread emails in INBOX
    Then the search should fail with an error that contains "fetch failed"

  Scenario: En sökning utan träffar är fortfarande ett tomt resultat
    Given SEARCH matches nothing
    When I search for unread emails in INBOX
    Then the result should be empty
