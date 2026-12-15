Feature: Sökningar med många träffar låser inte servern
  Som en MCP-klient
  vill jag kunna söka i en mapp med tusentals träffar
  utan att ett jättelikt FETCH-svar kraschar IMAP-tolkningen och låser servern.

  Scenario: Metadata hämtas i delar
    Given a search matches 450 emails
    When I search for the subject "Brev" with max_results 200
    Then I should get the 200 newest hits
    And the metadata should have been fetched with at least 2 FETCH commands
    And no FETCH command should have covered more than 200 emails

  Scenario: Antalet träffar har ett tak som syns i verktygets schema
    When I read the schema for search_emails
    Then max_results should have the default 50 and be limited to 1–200

  Scenario: För stort max_results avvisas
    Given a search matches 450 emails
    When I call search_emails with max_results 3000
    Then the call should be rejected without anything being fetched
