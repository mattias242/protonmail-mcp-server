Feature: Samma slags parameter beter sig likadant i alla verktyg
  Som modell som anropar verktygen
  vill jag att ett UID, en bilaga eller ett tal tas emot på samma sätt överallt
  så att ett anrop inte avvisas med ett engelskt valideringsfel i ett verktyg när det fungerar i ett annat.

  Scenario Outline: Ett UID som JSON-tal fungerar i alla verktyg som tar ett UID
    Given there is no email with UID 70
    When I call <verktyg> with UID 70 as a number
    Then the UID should have been received as "70"

    Examples:
      | verktyg              |
      | get_email            |
      | get_email_headers    |
      | get_attachment       |
      | get_thread           |
      | reply_to_email       |
      | forward_email        |
      | create_reply_draft   |
      | create_forward_draft |
      | update_draft         |
      | send_draft           |
      | mark_email_read      |
      | flag_email           |

  Scenario Outline: En ensam bilaga kan anges som sträng
    When I call <verktyg> with the attachment "rapport.pdf" as a string
    Then the attachments ["rapport.pdf"] should have been read in

    Examples:
      | verktyg        |
      | send_email     |
      | reply_to_email |
      | forward_email  |

  Scenario Outline: Tal och sanningsvärden som sträng tas emot överallt
    When I call <verktyg> with <parameter> set to the string "<värde>"
    Then the call should not be rejected by the validation

    Examples:
      | verktyg       | parameter    | värde |
      | search_emails | unseen       | true  |
      | search_emails | flagged      | true  |
      | search_emails | larger_than  | 1000  |
      | search_emails | max_results  | 10    |
      | list_emails   | page         | 2     |
      | get_thread    | max_messages | 10    |
