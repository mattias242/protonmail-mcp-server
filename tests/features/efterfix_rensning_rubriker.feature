Feature: get_email_headers cleans and marks the headers
  As a user of an LLM that reads my email
  I want the quick header tool too to remove invisible characters and mark the content as untrusted
  so that a sender cannot reach the model with hidden instructions via the headers.

  Scenario: Tag characters in a subject with raw UTF-8 are removed and flagged
    Given an email whose headers are "Subject: hej <taggar>"
    When I fetch the headers with get_email_headers
    Then the header subject should be "hej"
    And no field in the response should contain invisible characters
    And sanitized should count subject
    And suspicious_content should mention tag characters
    And the response should have untrusted_content_notice

  Scenario: An RFC 2047 word without hidden characters stays encoded
    Given an email whose headers are "Subject: =?UTF-8?B?w4RyZW5kZQ==?="
    When I fetch the headers with get_email_headers
    Then the header subject should be "=?UTF-8?B?w4RyZW5kZQ==?="
    And suspicious_content should be empty

  Scenario: An RFC 2047 word that has hidden characters when decoded is shown decoded and cleaned
    Given an email whose headers are "Subject: =?utf-8?b?<base64 för 'Hej' och taggtecken>?="
    When I fetch the headers with get_email_headers
    Then the header subject should be "Hej"
    And no field in the response should contain invisible characters
    And suspicious_content should mention tag characters

  Scenario: A Message-ID with tag characters is shown only as an ASCII msg-id
    Given an email whose headers are "Message-ID: <a<taggar>@x> <ok@x>"
    When I fetch the headers with get_email_headers
    Then the header message_id should be "<ok@x>"
    And no field in the response should contain invisible characters

  Scenario: Bidi in a display name is removed but invisible characters in the address are made visible
    Given an email whose headers are "From: Anna<rlo> <an<zw>na@x.se>"
    When I fetch the headers with get_email_headers
    Then the header from should be "Anna <an[U+200B]na@x.se>"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address
