Feature: Nya mejl i en tom mapp
  Som modell som håller koll på en mapp som ofta är tom (inbox zero, en etikett)
  vill jag att verktygen och bevakningen fungerar även när mappen är tom
  så att jag inte får ett fel i stället för "inga nya mejl".

  Bridge svarar "NO no such message" på UID SEARCH UID n:* i en mapp utan
  mejl, i stället för ett tomt svar.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And Bridge has the empty mailbox "Labels/Tom" and the mailbox "Folders/Kunder" with the email 7

  Scenario: check_new_emails i en tom mapp som inte bevakas
    Given the server only watches INBOX
    And check_new_emails has been called for "Labels/Tom"
    When I call check_new_emails for "Labels/Tom"
    Then the response should contain no emails

  Scenario: wait_for_new_email i en tom mapp som inte bevakas går ut utan fel
    Given the server only watches INBOX
    And check_new_emails has been called for "Labels/Tom"
    When I wait for new emails in "Labels/Tom" for at most 1 seconds
    Then the wait should have timed out without an error

  Scenario: Ett mejl som försvinner ur en bevakad tom mapp innan bevakningen söker
    Given the server watches "Labels/Tom"
    When an email arrives in "Labels/Tom" and is moved away before the watcher has time to search
    Then the watcher should still watch "Labels/Tom" without errors
    When an email with the subject "Stannar" arrives in "Labels/Tom"
    Then the event queue for "Labels/Tom" should contain the email with the subject "Stannar"

  Scenario: Bevakningen återansluter till en mapp som har tömts
    Given the server watches "Folders/Kunder"
    When email 7 is moved out of "Folders/Kunder"
    And Bridge is restarted
    Then the watcher should have reconnected to "Folders/Kunder" without errors
