Feature: Svaren talar om vilken mapp ett UID hör till
  Som en MCP-klient
  vill jag att varje brev i svaren anger sin mapp
  eftersom ett UID bara är unikt inom en mapp och samma nummer i INBOX är ett annat brev.

  Scenario: Brev listade i en etikett anger etiketten som mapp
    Given the label "Labels/Kvitto" contains the email with UID "14"
    When I list emails in "Labels/Kvitto"
    Then every email in the list should have mailbox "Labels/Kvitto"
    And the response should give mailbox "Labels/Kvitto"

  Scenario: Sökträffar anger mappen de hittades i
    Given a search in "Starred" gives the email with UID "14"
    When I search emails in "Starred"
    Then every search hit should have mailbox "Starred"

  Scenario: Ett hämtat brev anger sin mapp
    Given the email with UID "14" is in "Archive"
    When I fetch the email with UID "14" from "Archive"
    Then the email should have mailbox "Archive"
