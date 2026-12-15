Feature: get_thread har tak och blockerar inte andra verktyg
  Som användare av MCP-servern
  vill jag att "visa konversationen" alltid blir klar inom rimlig tid
  så att ett mejl med en enorm References-header inte låser alla andra verktyg.

  Varje SEARCH i All Mail tar 3–8 s hos Bridge. References styrs av avsändaren
  och kan innehålla tusentals påhittade ID:n.

  Background:
    Given a mailbox "All Mail" with the emails
      | uid  | from             | subject        | date                            | message_id | in_reply_to | references  |
      | 1001 | anna@example.com | Offert         | Mon, 05 Oct 2026 09:00:00 +0200 | <a@x>      |             |             |
      | 1002 | m@neomeda.se     | Re: Offert     | Mon, 05 Oct 2026 10:00:00 +0200 | <b@x>      | <a@x>       | <a@x>       |

  Scenario: Ett mejl med tusentals påhittade ID:n i References ger ett begränsat antal sökningar
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX
    Then Bridge should have received at most 10 searches
    And the conversation should not be complete
    And the note should mention "söktes inte"

  Scenario: Det närmaste föräldramejlet hittas trots skräp i References
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX
    Then the conversation should contain All Mail UID "1002"

  Scenario: Sökningen stannar när tidsbudgeten är slut
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    And every search in All Mail takes 25 seconds
    When I fetch the conversation for UID "9" in INBOX
    Then Bridge should have received at most 3 searches
    And the conversation should not be complete
    And the note should mention "tidsgränsen"

  Scenario: Andra verktygsanrop får köra mellan sökningarna
    Given an email in INBOX and All Mail with UID "9" that replies to "<b@x>" and has 5000 made-up IDs in References
    When I fetch the conversation for UID "9" in INBOX while another tool call waits for the connection
    Then the second call should have run before the conversation's second search

  Scenario: En vanlig konversation är fortfarande komplett
    Given a mailbox INBOX where UID "7" is the email with Message-ID "<b@x>"
    When I fetch the conversation for UID "7" in INBOX
    Then the conversation should consist of All Mail UIDs "1001, 1002" in date order
    And the conversation should be complete

  Scenario: Ett startmejl utan Message-ID returneras med den mapp där dess UID gäller
    Given a mailbox "INBOX" with the emails
      | uid | from             | subject | date                            | message_id |
      | 70  | anna@example.com | Utan ID | Mon, 05 Oct 2026 09:00:00 +0200 |            |
    When I fetch the conversation for UID "70" in INBOX
    Then the conversation should consist of UIDs "70"
    And every email should have mailbox "INBOX"
    And the conversation should not be complete
    And the note should mention "mailbox="INBOX""

  Scenario: Verktygsbeskrivningen säger att varje mejl läses i sitt eget mailbox-fält
    Then the description of get_thread should point to each email's mailbox field
