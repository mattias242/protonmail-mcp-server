Feature: Läsverktyg som tar ett UID kräver mappen som UID:t kom från
  Som modell som läser mejl med UID:n från get_thread, utkast och sökningar
  vill jag att get_email och get_email_headers kräver mailbox
  eftersom samma UID i INBOX är ett annat mejl, och ett tyst felaktigt mejl kan leda till svar till fel person.

  Scenario Outline: Ett läsverktyg utan mapp avvisas innan något läses
    When I call <verktyg> with uid "70" without a mailbox
    Then the call should be rejected because mailbox is missing
    And no email should have been read

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario Outline: Ett läsverktyg med mappen från trådsvaret läser i den mappen
    Given "All Mail" has the email with UID "70"
    When I call <verktyg> with uid "70" in the mailbox "All Mail"
    Then the email with UID "70" should have been read in "All Mail"

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario Outline: Beskrivningen säger att mailbox är obligatorisk och varför
    When I read the schema for <verktyg>
    Then mailbox should be required without a default
    And the description should say that the UID is per mailbox

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario: Rubrikerna beskrivs som råa värden
    When I read the schema for get_email_headers
    Then the description should say that the values are raw and that RFC 2047-encoded words are not decoded
    And the description should say that a missing header is not included as a key
    And the description should point to get_email for readable text
