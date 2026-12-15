Feature: get_thread has limits and does not block other tools
  As a user of the MCP server
  I want "show the conversation" always to finish within a reasonable time
  so that an email with a huge References header does not lock all other tools.

  Every SEARCH in All Mail takes 3–8 s in Bridge. References is controlled by the sender
  and can contain thousands of made-up IDs.

  Background:
    Given a mailbox "All Mail" with the emails
      | uid  | from             | subject        | date                            | message_id | in_reply_to | references  |
      | 1001 | anna@example.com | Offert         | Mon, 05 Oct 2026 09:00:00 +0200 | <a@x>      |             |             |
      | 1002 | m@neomeda.se     | Re: Offert     | Mon, 05 Oct 2026 10:00:00 +0200 | <b@x>      | <a@x>       | <a@x>       |

  Scenario: An email with thousands of made-up IDs in References gives a limited number of searches
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX
    Then Bridge should have received at most 10 searches
    And the conversation should not be complete
    And the note should mention "söktes inte"

  Scenario: The nearest parent email is found despite junk in References
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX
    Then the conversation should contain All Mail UID "1002"

  Scenario: The search stops when the time budget is used up
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    And every search in All Mail takes 25 seconds
    When I fetch the conversation for UID "9" in INBOX
    Then Bridge should have received at most 3 searches
    And the conversation should not be complete
    And the note should mention "tidsgränsen"

  Scenario: Other tool calls get to run between the searches
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX while another tool call waits for the connection
    Then the second call should have run before the conversation's second search

  Scenario: An ordinary conversation is still complete
    Given a mailbox INBOX where UID "7" is the email with Message-ID "<b@x>"
    When I fetch the conversation for UID "7" in INBOX
    Then the conversation should consist of All Mail UIDs "1001, 1002" in date order
    And the conversation should be complete

  Scenario: A starting email without a Message-ID is returned with the mailbox where its UID applies
    Given a mailbox "INBOX" with the emails
      | uid | from             | subject | date                            | message_id |
      | 70  | anna@example.com | Utan ID | Mon, 05 Oct 2026 09:00:00 +0200 |            |
    When I fetch the conversation for UID "70" in INBOX
    Then the conversation should consist of UIDs "70"
    And every email should have mailbox "INBOX"
    And the conversation should not be complete
    And the note should mention "mailbox="INBOX""

  Scenario: The tool description says that every email is read in its own mailbox field
    Then the description of get_thread should point to each email's mailbox field
