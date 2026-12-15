Feature: Hämta en hel konversation med get_thread
  Som en MCP-klient
  vill jag kunna hämta alla mejl i samma konversation som ett mejl
  för att förstå sammanhanget innan jag svarar.

  Bridge saknar IMAP THREAD. Konversationen byggs av Message-ID,
  In-Reply-To och References, och söks i All Mail så att både mottagna
  och skickade mejl kommer med.

  Background:
    Given a mailbox "All Mail" with the emails
      | uid  | from               | subject          | date                            | message_id | in_reply_to | references      |
      | 1001 | anna@example.com   | Offert           | Mon, 05 Oct 2026 09:00:00 +0200 | <a@x>      |             |                 |
      | 1002 | m@neomeda.se       | Re: Offert       | Mon, 05 Oct 2026 10:00:00 +0200 | <b@x>      | <a@x>       | <a@x>           |
      | 1003 | anna@example.com   | Re: Re: Offert   | Tue, 06 Oct 2026 08:00:00 +0200 | <c@x>      | <b@x>       | <a@x> <b@x>     |
      | 1004 | bo@example.com     | Annat ärende     | Tue, 06 Oct 2026 09:00:00 +0200 | <d@x>      |             |                 |
      | 1005 | m@neomeda.se       | Re: Re: Offert   | Wed, 07 Oct 2026 08:00:00 +0200 | <e@x>      | <c@x>       | <c@x>           |
    And a mailbox INBOX where UID "7" is the email with Message-ID "<c@x>"

  Scenario: Hela konversationen hämtas från ett mejl mitt i tråden
    When I fetch the conversation for UID "7" in INBOX
    Then the conversation should consist of All Mail UIDs "1001, 1002, 1003, 1005" in date order
    And every email should have mailbox "All Mail"
    And the conversation should be complete

  Scenario: Taket för antal mejl respekteras
    When I fetch the conversation for UID "7" in INBOX with max_messages 2
    Then the conversation should contain 2 emails
    And the conversation should not be complete

  Scenario: Ett mejl utan svar är en konversation med ett mejl
    Given a mailbox INBOX where UID "8" is the email with Message-ID "<d@x>"
    When I fetch the conversation for UID "8" in INBOX
    Then the conversation should consist of All Mail UIDs "1004" in date order

  Scenario: Ett UID som inte finns ger ett begripligt fel
    When I fetch the conversation for UID "999" in INBOX
    Then the fetch should be rejected with "Inget meddelande med UID 999"
