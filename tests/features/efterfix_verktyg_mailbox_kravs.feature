Feature: Writing tools require the mailbox the UID came from
  As an MCP client
  I want tools that change emails to require me to give the mailbox
  since a UID only applies in its mailbox and the same number in INBOX is another email.

  Scenario Outline: A writing tool without a mailbox is rejected before anything changes
    Given INBOX has another email with UID "14"
    When I call <verktyg> with uid "14" without a mailbox
    Then the call should be rejected because mailbox is missing
    And no email should have changed

    Examples:
      | verktyg           |
      | delete_email      |
      | move_email        |
      | mark_email_read   |
      | mark_email_unread |

  Scenario Outline: A writing tool with the mailbox from the listing affects the email in that mailbox
    Given INBOX has another email with UID "14"
    When I call <verktyg> with uid "14" in the mailbox "Labels/Kvitto"
    Then the change should apply to the email with UID "14" in "Labels/Kvitto"

    Examples:
      | verktyg           |
      | move_email        |
      | mark_email_read   |
      | mark_email_unread |

  Scenario Outline: The tool description says that mailbox is required and why
    When I read the tool description for <verktyg>
    Then mailbox should be required without a default
    And the description should say that the UID is per mailbox

    Examples:
      | verktyg           |
      | delete_email      |
      | move_email        |
      | mark_email_read   |
      | mark_email_unread |

  # get_email and get_email_headers require mailbox since llm-kontrakt (K4),
  # see llm_kontrakt_lasverktyg_mailbox.feature
  Scenario Outline: Listing and search tools still default to INBOX
    When I read the tool description for <verktyg>
    Then mailbox should have the default "INBOX"

    Examples:
      | verktyg           |
      | list_emails       |
      | search_emails     |
