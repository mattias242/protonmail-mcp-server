Feature: Verktygen talar om vad de gör med brevlådan
  Som MCP-klient som frågar användaren innan riskabla åtgärder
  vill jag att varje verktyg är märkt med titel och annoteringar
  så att läsverktyg kan godkännas automatiskt medan radering och skick kräver godkännande.

  Scenario: Alla verktyg har titel och annoteringar
    When the client lists the tools
    Then every tool should have a title
    And every tool should have annotations for read-only, destructive, idempotent and open world

  Scenario Outline: Läsverktyg är märkta som läs-endast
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

  Scenario Outline: Verktyg som raderar, flyttar eller ersätter är destruktiva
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

  Scenario Outline: Verktyg som skickar mejl till omvärlden är märkta som öppen värld
    When the client lists the tools
    Then <verktyg> should reach the outside world
    And <verktyg> should be destructive

    Examples:
      | verktyg        |
      | send_email     |
      | reply_to_email |
      | forward_email  |
      | send_draft     |

  Scenario Outline: Att sätta samma markering igen ändrar inget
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

  Scenario Outline: Utkast skapas utan att något skickas eller skrivs över
    When the client lists the tools
    Then <verktyg> should not be destructive
    And <verktyg> should not reach the outside world

    Examples:
      | verktyg              |
      | create_draft         |
      | create_reply_draft   |
      | create_forward_draft |
