Feature: Andra verktyg fungerar medan en permanent radering väntar på Bridge
  Som en MCP-klient
  vill jag kunna använda andra verktyg medan delete_email(permanent=True) väntar
  upp till 45 s på att Bridge genomför en radering som först nekades med Code=2501,
  eftersom väntan bara gäller Bridges händelsehämtning och inte behöver anslutningen.

  Scenario: Ett annat verktyg svarar medan raderingen väntar
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<b@x>" is in "INBOX" with UID "1"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and the emails remain
    When I delete the UID list "5" in "Trash" permanently and at the same time mark UID "1" in "INBOX" as read
    Then the flag change should have answered while the deletion was still waiting
    And the tool should give an error that mentions "finns kvar i Trash"
