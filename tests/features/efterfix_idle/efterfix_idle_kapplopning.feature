Feature: Bevakningen missar inga mejl som kommer medan den hämtar eller förnyar
  Som modell som väntar på nya mejl
  vill jag att varje nytt mejl syns direkt
  så att jag inte svarar "inga nya mejl" när ett mejl faktiskt har kommit.

  Bridge skickar köade uppdateringar (* n EXISTS) i svaret på nästa kommando
  i mappen och aldrig igen. Kommer ett mejl medan bevakningen söker eller
  hämtar, hamnar EXISTS i det svaret i stället för i IDLE. Kommer det mellan
  DONE och OK vid förnyelsen, hamnar det i IDLE-kön för den omgång som just
  avslutas.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario: Ett mejl som kommer medan bevakningen hämtar ett annat syns direkt
    Given watching INBOX has started with renewal every 60.0 seconds
    When an email arrives in INBOX and another arrives while the watcher fetches the first
    Then the event queue for INBOX should contain the UIDs "4,5" within 2.0 seconds

  Scenario: Ett mejl som kommer medan bevakningen söker syns direkt
    Given watching INBOX has started with renewal every 60.0 seconds
    When an email arrives in INBOX and another arrives while the watcher searches for the first
    Then the event queue for INBOX should contain the UIDs "4,5" within 2.0 seconds

  Scenario: Ett mejl som kommer precis när IDLE förnyas syns direkt
    Given watching INBOX has started with renewal every 0.3 seconds
    When an email arrives in INBOX just as IDLE is renewed
    Then the event queue for INBOX should contain the UIDs "4" within 2.0 seconds

  Scenario: check_new_emails visar mejlet som kom under hämtningen
    Given watching INBOX has started with renewal every 60.0 seconds
    And check_new_emails has been called for INBOX
    When an email arrives in INBOX and another arrives while the watcher fetches the first
    And 1.0 seconds have passed
    And I call check_new_emails for INBOX
    Then the response should contain the UIDs "5,4"
