Feature: Permanent radering rapporterar det som faktiskt hände
  Som en MCP-klient
  vill jag att delete_email(permanent=True) svarar "raderat" när mejlen är borta
  och att inga utkast blir kvar osynliga i All Mail,
  även när Bridge först nekar raderingen och genomför den när den synkar med Proton.

  Scenario: Bridge nekar med Code=2501 men raderar ändå
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And the email "<b@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" but still deletes shortly afterwards
    When I delete the UID list "5, 6" in "Trash" permanently
    Then the tool should answer that UID "5, 6" succeeded
    And the email "<a@x>" should not be in any view, not even All Mail
    And Bridge should never have received EXPUNGE without a UID

  Scenario: Mejlet finns kvar efter väntan och rapporteras som misslyckat
    Given the email "<a@x>" is in "Trash" with UID "5" and in All Mail with UID "50"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" and the emails remain
    When I delete the email with UID "5" in "Trash" permanently
    Then the tool should give an error that mentions "finns kvar i Trash"
    And the email "<a@x>" should only be in "Trash, All Mail"

  Scenario: Ett utkast som blir föräldralöst i All Mail raderas via Trash
    Given the draft "<d@x>" is in "Trash" with UID "6" and in All Mail with UID "51"
    And Bridge answers NO with Code=2501 to permanent deletion in "Trash" but still deletes shortly afterwards
    When I delete the email with UID "6" in "Trash" permanently
    Then the tool should answer that it succeeded
    And the email "<d@x>" should not be in any view, not even All Mail
