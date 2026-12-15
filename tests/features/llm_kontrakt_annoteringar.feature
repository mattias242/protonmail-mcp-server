Feature: The tools say what they do with the mailbox
  As an MCP client that asks the user before risky actions
  I want every tool to be marked with a title and annotations
  so that reading tools can be approved automatically while deletion and sending require approval.

  Scenario: All tools have a title and annotations
    When the client lists the tools
    Then every tool should have a title
    And every tool should have annotations for read-only, destructive, idempotent and open world

  Scenario Outline: Reading tools are marked as read-only
    When the client lists the tools
    Then <verktyg> should be read-only
    And <verktyg> should not reach the outside world

    Examples:
      | verktyg            |
      | list_mailboxes     |
      | get_mailbox_status |
      | list_emails        |
      | get_email          |
      | get_email_headers  |
      | search_emails      |
      | get_thread         |

  Scenario Outline: Tools that delete, move or replace are destructive
    When the client lists the tools
    Then <verktyg> should be destructive

    Examples:
      | verktyg       |
      | delete_email  |
      | move_email    |
      | remove_label  |
      | delete_folder |
      | rename_folder |
      | update_draft  |

  Scenario Outline: Tools that send email to the outside world are marked as open world
    When the client lists the tools
    Then <verktyg> should reach the outside world
    And <verktyg> should be destructive

    Examples:
      | verktyg        |
      | send_email     |
      | reply_to_email |
      | forward_email  |
      | send_draft     |

  Scenario Outline: Setting the same flag again changes nothing
    When the client lists the tools
    Then <verktyg> should be idempotent
    And <verktyg> should not be destructive

    Examples:
      | verktyg           |
      | mark_email_read   |
      | mark_email_unread |
      | flag_email        |
      | unflag_email      |
      | add_label         |

  Scenario Outline: Drafts are created without anything being sent or overwritten
    When the client lists the tools
    Then <verktyg> should not be destructive
    And <verktyg> should not reach the outside world

    Examples:
      | verktyg              |
      | create_draft         |
      | create_reply_draft   |
      | create_forward_draft |
