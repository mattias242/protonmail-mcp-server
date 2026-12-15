Feature: En långsam lyssnare stoppar inte bevakningen
  Som modell som prenumererar på nya mejl
  vill jag att bevakningen fortsätter direkt efter varje nytt mejl
  så att en session som har slutat läsa inte fördröjer nästa mejl.

  Lyssnarna (t.ex. resursnotiserna) körs som egna uppgifter; bevakningen
  startar om IDLE utan att vänta på dem, och stop() städar även dem.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3
    And watching INBOX has started with a listener that hangs

  Scenario: Nästa mejl syns direkt fast lyssnaren inte har svarat
    When an email with the subject "Först" arrives in INBOX and the listener has been called
    And an email with the subject "Sedan" arrives in INBOX
    Then the event queue for INBOX should contain the UIDs "4,5" within 1.0 seconds
    And the listener should have been called for both emails

  Scenario: stop avbryter lyssnare som fortfarande körs
    When an email with the subject "Först" arrives in INBOX and the listener has been called
    And the watcher is stopped
    Then the listener call should have been cancelled
    And no watcher tasks or notification tasks should remain
