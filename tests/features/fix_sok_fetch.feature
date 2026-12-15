Feature: Sökresultatet innehåller bara brev som faktiskt hämtades
  Som en MCP-klient
  vill jag att varje träff i ett sökresultat är ett riktigt brev med headers
  så att jag inte får fantommejl eller dubbletter.

  Scenario: En flaggändring från en annan klient under sökningen blir inget fantommejl
    Given a search in INBOX matches emails 1 and 2 with UID "20" and "30"
    And the server sends an unsolicited flag change for UID "999" in the middle of the response
    When I search for unread emails
    Then the hits should have UID "30" och "20"

  Scenario: Samma brev två gånger i svaret ger en träff
    Given a search in INBOX matches emails 1 and 2 with UID "20" and "30"
    And the server sends the email with UID "20" once more
    When I search for unread emails
    Then the hits should have UID "30" och "20"

  Scenario: UID efter header-datat, som Bridge skickar vid UID FETCH
    Given the server puts UID after the header data for the email with UID "11319"
    When I search for unread emails
    Then the hits should have UID "11319"
    And the hit should have the subject "Hej"
