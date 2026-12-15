Feature: Replying to and forwarding an email that does not exist gives an actionable error
  As a model that replies to emails
  I want to know that the UID does not exist in the mailbox
  instead of a silent false, so that I correct mailbox instead of guessing.

  Scenario Outline: A UID from the wrong mailbox
    Given the mailbox "INBOX" has no message with UID "99"
    When I call <verktyg> with uid "99" in the mailbox "INBOX"
    Then the call should fail with the text "Inget meddelande med UID 99 i INBOX"
    And the error should say that UIDs are per mailbox
    And no email should have been sent

    Examples:
      | verktyg        |
      | reply_to_email |
      | forward_email  |
