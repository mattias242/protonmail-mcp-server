Feature: Attachments in an email have an index and can be extracted
  As an MCP client that reads an email with get_email
  I want every attachment to have an index and a stable identifier
  so that I can fetch exactly the attachment I see in the list.

  Scenario: Every attachment gets an index and a MIME part number
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When the email is parsed
    Then the attachments should have the indexes 0, 1
    And the attachment with index 0 should have the part number "2"
    And the attachment with index 1 should have the part number "3"

  Scenario: The attachment's content is extracted with the same index as in the list
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When attachment 1 is extracted from the raw email
    Then the extracted attachment should be called "b.png" with the type "image/png"
    And the content should be the attachment's original bytes
    And the size should match the list in get_email

  Scenario: An attached email is extracted as the whole message
    Given an email with an attached email with the subject "Inre"
    When attachment 0 is extracted from the raw email
    Then the extracted attachment should have the type "message/rfc822"
    And the content should be an email with the subject "Inre"
    And the size should match the list in get_email

  Scenario: An index outside the list gives an error that states the number of attachments
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When attachment 2 is extracted from the raw email
    Then the extraction should be rejected with an error that mentions "2 bilagor"
