Feature: Message-ID, In-Reply-To and References cannot smuggle hidden text
  As a user of an LLM that reads my email
  I want the identifiers in an email to be shown only as the ASCII <msg-id> they should be
  so that a sender cannot hide invisible instructions in them.

  Scenario Outline: An encoded word with tag characters in <rubrik> does not reach the model via get_email
    Given an email where <rubrik> is "<x=?utf-8?b?TAGGAR?=@x.com>"
    When I fetch the email with get_email
    Then no field in the response should contain tag characters
    And <fält> should be "<x=?utf-8?b?TAGGAR?=@x.com>"
    And suspicious_content should mention tag characters

    Examples:
      | rubrik      | fält        |
      | Message-ID  | message_id  |
      | In-Reply-To | in_reply_to |
      | References  | references  |

  Scenario: Raw UTF-8 with tag characters in Message-ID is left out
    Given an email where the Message-ID is raw UTF-8 with tag characters
    When I fetch the email with get_email
    Then no field in the response should contain tag characters
    And message_id should be empty
    And suspicious_content should mention tag characters

  Scenario: An ordinary References header is shown as msg-ids
    Given an email where References is "<a@x.se>\r\n <b@y.se>"
    When I fetch the email with get_email
    Then references should be "<a@x.se> <b@y.se>"
    And suspicious_content should be empty

  Scenario Outline: Tag characters in <rubrik> do not reach the model via the listings
    Given a thread where the start email's <rubrik> is "<x=?utf-8?b?TAGGAR?=@x.com>"
    When I fetch the listing row
    Then no field in the row should contain tag characters
    And the row should have suspicious_content that mentions tag characters

    Examples:
      | rubrik      |
      | Message-ID  |
      | In-Reply-To |
      | References  |
