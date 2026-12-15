Feature: Fetch a whole conversation with get_thread
  As an MCP client
  I want to be able to fetch all emails in the same conversation as an email
  to understand the context before I reply.

  Bridge lacks IMAP THREAD. The conversation is built from Message-ID,
  In-Reply-To and References, and searched in All Mail so that both received
  and sent emails are included.

  Background:
    Given a mailbox "All Mail" with the emails
      | uid  | from               | subject          | date                            | message_id | in_reply_to | references      |
      | 1001 | anna@example.com   | Offert           | Mon, 05 Oct 2026 09:00:00 +0200 | <a@x>      |             |                 |
      | 1002 | m@neomeda.se       | Re: Offert       | Mon, 05 Oct 2026 10:00:00 +0200 | <b@x>      | <a@x>       | <a@x>           |
      | 1003 | anna@example.com   | Re: Re: Offert   | Tue, 06 Oct 2026 08:00:00 +0200 | <c@x>      | <b@x>       | <a@x> <b@x>     |
      | 1004 | bo@example.com     | Annat ärende     | Tue, 06 Oct 2026 09:00:00 +0200 | <d@x>      |             |                 |
      | 1005 | m@neomeda.se       | Re: Re: Offert   | Wed, 07 Oct 2026 08:00:00 +0200 | <e@x>      | <c@x>       | <c@x>           |
    And a mailbox INBOX where UID "7" is the email with Message-ID "<c@x>"

  Scenario: The whole conversation is fetched from an email in the middle of the thread
    When I fetch the conversation for UID "7" in INBOX
    Then the conversation should consist of All Mail UIDs "1001, 1002, 1003, 1005" in date order
    And every email should have mailbox "All Mail"
    And the conversation should be complete

  Scenario: The cap on the number of emails is respected
    When I fetch the conversation for UID "7" in INBOX with max_messages 2
    Then the conversation should contain 2 emails
    And the conversation should not be complete

  Scenario: An email without replies is a conversation with one email
    Given a mailbox INBOX where UID "8" is the email with Message-ID "<d@x>"
    When I fetch the conversation for UID "8" in INBOX
    Then the conversation should consist of All Mail UIDs "1004" in date order

  Scenario: A UID that does not exist gives an understandable error
    When I fetch the conversation for UID "999" in INBOX
    Then the fetch should be rejected with "Inget meddelande med UID 999"
