Feature: Mappnamn med specialtecken
  Som en MCP-klient
  vill jag kunna använda mappar vars namn innehåller "%", "*" eller ".."
  eftersom Proton tillåter dem och det inte finns något filsystem bakom Bridge.

  Scenario: Namn med procent, asterisk och två punkter går att använda
    Given Bridge lists the mailbox "Labels/100% klart"
    And Bridge lists the mailbox "Folders/Viktigt*"
    And Bridge lists the mailbox "Folders/v1..v2"
    When I list the mailboxes
    And I fetch the status of every listed mailbox
    Then Bridge should have received back exactly the names that were listed

  Scenario: Namn med radbrytning avvisas utan att Bridge kontaktas
    When I fetch the status of a mailbox whose name contains a line break
    Then the call should be rejected as an invalid mailbox name
    And Bridge should not have received any command
