Feature: Notifications when the server's own tools change the mailbox
  As an MCP client subscribing to a mailbox, an email or the mailbox list
  I want a notification when the server's own tools change the resource
  (flag, move, delete, label, create folders, save drafts, send)
  so that I do not show stale data after something done in the same server.
  Changes made by other clients (the Proton app, the web) are only notified as
  new email in the watched mailboxes (PROTONMAIL_WATCH_MAILBOXES).

  Scenario: Marking as read notifies the mailbox and the email
    Given the client subscribes to "mailbox://INBOX, email://INBOX/42"
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, email://INBOX/42"

  Scenario: A move notifies the source mailbox, the target mailbox and the email
    Given the client subscribes to "mailbox://INBOX, mailbox://Archive, email://INBOX/42"
    When the client calls move_email with uid "42" from "INBOX" to "Archive"
    Then the client should get notifications about "mailbox://INBOX, mailbox://Archive, email://INBOX/42"

  Scenario: Deleting to the Trash notifies the mailbox and Trash
    Given the client subscribes to "mailbox://INBOX, mailbox://Trash"
    When the client calls delete_email with uid "42" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, mailbox://Trash"

  Scenario: A new folder notifies the mailbox list
    Given the client subscribes to "mailboxes://"
    When the client calls create_folder with the name "Folders/Kunder"
    Then the client should get notifications about "mailboxes://"

  Scenario: A rename notifies the mailbox list and both mailboxes
    Given the client subscribes to "mailboxes://, mailbox://Folders%2FA, mailbox://Folders%2FB"
    When the client renames the folder "Folders/A" to "Folders/B"
    Then the client should get notifications about "mailboxes://, mailbox://Folders%2FA, mailbox://Folders%2FB"

  Scenario: A sent email notifies Sent
    Given the client subscribes to "mailbox://Sent"
    When the client sends an email with send_email
    Then the client should get notifications about "mailbox://Sent"

  Scenario: With a list of UIDs only those that changed are notified
    Given the client subscribes to "mailbox://INBOX, email://INBOX/1, email://INBOX/2"
    And the flag change succeeds for UID "1" but fails for UID "2"
    When the client calls mark_email_read with the uid list "1, 2" in the mailbox "INBOX"
    Then the client should get notifications about "mailbox://INBOX, email://INBOX/1"

  Scenario: A failed tool call gives no notification
    Given the client subscribes to "mailbox://INBOX, email://INBOX/42"
    And Bridge refuses the flag change
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the call should fail
    And the client should not get any notification

  Scenario: Reading tools give no notification
    Given the client subscribes to "mailbox://INBOX"
    When the client calls list_emails in the mailbox "INBOX"
    Then the client should not get any notification

  Scenario: A session that does not read does not delay the tool response
    Given the client subscribes to "mailbox://INBOX"
    And the notifications to the subscribers hang
    When the client calls mark_email_read with uid "42" in the mailbox "INBOX"
    Then the tool response should come without waiting for the notifications

  Scenario: The resource descriptions say what is notified
    When the client lists the resource templates
    Then the description of "mailbox" should mention "PROTONMAIL_WATCH_MAILBOXES" and "andra klienter"
    And the description of "email" should mention "serverns egna verktyg" and "andra klienter"
