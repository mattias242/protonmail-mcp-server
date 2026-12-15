Feature: Vattenmärket för nya mejl går inte att förgifta
  Som användare
  vill jag att inget anrop kan få servern att hoppa över riktiga nya mejl
  så att ett mejl aldrig försvinner ur "nya mejl" för att någon angav ett konstigt UID.

  Vattenmärket flyttas bara framåt, bara till det högsta UID som faktiskt
  visats, och aldrig förbi det senaste mejlet i mappen. since_uid är en
  engångsfråga och ändrar det inte.

  Background:
    Given a Bridge with IDLE where INBOX has the emails 1, 2 and 3

  Scenario Outline: Ett påhittat högt since_uid får inte dölja nästa mejl
    Given <watching>
    And I have called check_new_emails for INBOX
    When I call check_new_emails for INBOX with since_uid "999999999"
    Then the response should contain no emails
    When an email with the subject "Offert" arrives in INBOX
    And I wait for new emails in INBOX for at most 5 seconds
    Then the response should contain the UIDs "4" with mailbox "INBOX"

    Examples:
      | watching                |
      | the server watches INBOX   |
      | watching is switched off |

  Scenario: since_uid ändrar inte vattenmärket bakåt eller framåt
    Given the server watches INBOX
    And I have called check_new_emails for INBOX
    When I call check_new_emails for INBOX with since_uid "1"
    Then the response should contain the UIDs "3,2" with mailbox "INBOX"
    When I call check_new_emails for INBOX
    Then the response should contain no emails

  Scenario: En annan mapp påverkar inte INBOX vattenmärke
    Given the server watches INBOX
    And I have called check_new_emails for INBOX
    When an email with the subject "Offert" arrives in INBOX
    And I call check_new_emails for "Folders/Kunder" with since_uid "999999999"
    And I wait for new emails in INBOX for at most 5 seconds
    Then the response should contain the UIDs "4" with mailbox "INBOX"

  Scenario: wait_for_new_email som går ut flyttar inte vattenmärket
    Given watching is switched off
    And I have called check_new_emails for INBOX
    When I wait for new emails in INBOX for at most 1 seconds
    Then the high-water mark for INBOX should be UID 3
