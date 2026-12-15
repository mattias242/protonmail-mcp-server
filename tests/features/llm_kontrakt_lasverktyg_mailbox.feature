Feature: Reading tools that take a UID require the mailbox the UID came from
  As a model reading emails with UIDs from get_thread, drafts and searches
  I want get_email and get_email_headers to require mailbox
  since the same UID in INBOX is another email, and a silently wrong email can lead to a reply to the wrong person.

  Scenario Outline: A reading tool without a mailbox is rejected before anything is read
    When I call <verktyg> with uid "70" without a mailbox
    Then the call should be rejected because mailbox is missing
    And no email should have been read

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario Outline: A reading tool with the mailbox from the thread response reads in that mailbox
    Given "All Mail" has the email with UID "70"
    When I call <verktyg> with uid "70" in the mailbox "All Mail"
    Then the email with UID "70" should have been read in "All Mail"

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario Outline: The description says that mailbox is required and why
    When I read the schema for <verktyg>
    Then mailbox should be required without a default
    And the description should say that the UID is per mailbox

    Examples:
      | verktyg           |
      | get_email         |
      | get_email_headers |

  Scenario: The headers are described as raw values
    When I read the schema for get_email_headers
    Then the description should say that the values are raw and that RFC 2047-encoded words are not decoded
    And the description should say that a missing header is not included as a key
    And the description should point to get_email for readable text
