Feature: The same kind of parameter behaves the same in all tools
  As a model calling the tools
  I want a UID, an attachment or a number to be accepted the same way everywhere
  so that a call is not rejected with an English validation error in one tool when it works in another.

  Scenario Outline: A UID as a JSON number works in all tools that take a UID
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

  Scenario Outline: A single attachment can be given as a string
    When I call <verktyg> with the attachment "rapport.pdf" as a string
    Then the attachments ["rapport.pdf"] should have been read in

    Examples:
      | verktyg        |
      | send_email     |
      | reply_to_email |
      | forward_email  |

  Scenario Outline: Numbers and booleans as strings are accepted everywhere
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
