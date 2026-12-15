Feature: Mappnamn som innehåller "* " listas med rätt namn
  Som en MCP-klient
  vill jag att en mapp som heter "Folders/* Viktigt" listas med just det namnet,
  så att namnet jag får från list_mailboxes går att använda i nästa anrop.

  Scenario: En mapp med "* " i namnet listas oförändrad
    Given a real connection to a Bridge with the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b"
    When I list the mailboxes over the connection
    Then the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b" should be listed
    And no mailbox should be called "Folders/Viktigt"

  Scenario: Det listade namnet går att använda direkt
    Given a real connection to a Bridge with the mailboxes "INBOX", "Folders/* Viktigt" and "Labels/a* b"
    When I list the emails in every listed mailbox over the connection
    Then every mailbox should be openable
