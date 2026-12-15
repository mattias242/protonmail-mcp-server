Feature: Skrivverktyg kräver mappen som UID:t kom från
  Som en MCP-klient
  vill jag att verktyg som ändrar brev kräver att jag anger mapp
  eftersom ett UID bara gäller i sin mapp och samma nummer i INBOX är ett annat brev.

  Scenario Outline: Ett skrivverktyg utan mapp avvisas innan något ändras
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

  Scenario Outline: Ett skrivverktyg med mappen från listningen påverkar brevet i den mappen
    Given INBOX has another email with UID "14"
    When I call <verktyg> with uid "14" in the mailbox "Labels/Kvitto"
    Then the change should apply to the email with UID "14" in "Labels/Kvitto"

    Examples:
      | verktyg           |
      | move_email        |
      | mark_email_read   |
      | mark_email_unread |

  Scenario Outline: Verktygsbeskrivningen säger att mailbox är obligatorisk och varför
    When I read the tool description for <verktyg>
    Then mailbox should be required without a default
    And the description should say that the UID is per mailbox

    Examples:
      | verktyg           |
      | delete_email      |
      | move_email        |
      | mark_email_read   |
      | mark_email_unread |

  # get_email och get_email_headers kräver mailbox sedan llm-kontrakt (K4),
  # se llm_kontrakt_lasverktyg_mailbox.feature
  Scenario Outline: Listnings- och sökverktyg har fortfarande INBOX som standard
    When I read the tool description for <verktyg>
    Then mailbox should have the default "INBOX"

    Examples:
      | verktyg           |
      | list_emails       |
      | search_emails     |
