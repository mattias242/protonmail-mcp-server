Feature: En session som kopplar ner glöms direkt
  Som drift av MCP-servern
  vill jag att prenumerationerna för en klient som kopplat ner tas bort när sessionen stängs
  och inte först när nästa notis till den misslyckas
  eftersom en server som körs länge annars samlar på sig döda sessioner.

  Scenario: Registret är tomt innan någon notis har skickats
    Given a real client session subscribes to "mailbox://INBOX" and "email://INBOX/42"
    When the client disconnects
    Then no session should remain in the subscription registry
    And no notification should have been sent
