Feature: send_draft räknar med att Bridge själv tar bort det skickade utkastet
  Som en användare som skickar ett granskat utkast
  vill jag att svaret säger rätt om utkastet togs bort
  så att jag inte får en falsk varning när Bridge redan har tagit bort det.

  Bridge lägger till <utkastets-id@protonmail.internalid> i References när ett utkast
  hämtas, och tar själv bort det refererade utkastet efter ett lyckat skick.

  Background:
    Given my account is "me@proton.me"
    And a draft from Proton with the internal id "utkast-7" to "asa@example.se"

  Scenario: Har Bridge redan tagit bort utkastet räknas det som borttaget
    Given Bridge removes the draft from Drafts when it is sent
    When I send the draft
    Then the SMTP recipients should be "asa@example.se"
    And Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning
    And no UID STORE or UID EXPUNGE should have been sent

  Scenario: Finns utkastet kvar efter skicket tar send_draft bort det
    When I send the draft
    Then Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning

  Scenario: Hinner Bridge ta bort utkastet medan send_draft raderar det blir det ingen varning
    Given Bridge removes the draft and answers NO when send_draft deletes it
    When I send the draft
    Then Drafts should contain 0 drafts
    And the response should say that the draft was removed without a warning

  Scenario: Har Bridge tagit bort utkastet i Proton men inte hunnit synka Drafts blir det ingen varning
    Given Bridge answers NO to "EXPUNGE"
    When I send the draft
    Then the SMTP recipients should be "asa@example.se"
    And the response should say that the draft was removed without a warning
    And the response should explain that Bridge removes the draft itself

  Scenario: Protons interna rubriker skickas inte, men referensen som Bridge behöver behålls
    When I send the draft
    Then the sent email should lack headers starting with "X-Pm-"
    And the sent email's "References" should contain "<utkast-7@protonmail.internalid>"
