Feature: Message-ID, In-Reply-To och References kan inte smuggla dold text
  Som användare av en LLM som läser min e-post
  vill jag att identifierarna i ett mejl bara visas som de ASCII-<msg-id> de ska vara
  så att en avsändare inte kan gömma osynliga instruktioner i dem.

  Scenario Outline: Ett kodat ord med taggtecken i <rubrik> når inte modellen via get_email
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

  Scenario: Rå UTF-8 med taggtecken i Message-ID tas inte med
    Given an email where the Message-ID is raw UTF-8 with tag characters
    When I fetch the email with get_email
    Then no field in the response should contain tag characters
    And message_id should be empty
    And suspicious_content should mention tag characters

  Scenario: En vanlig References-rubrik visas som msg-id:n
    Given an email where References is "<a@x.se>\r\n <b@y.se>"
    When I fetch the email with get_email
    Then references should be "<a@x.se> <b@y.se>"
    And suspicious_content should be empty

  Scenario Outline: Taggtecken i <rubrik> når inte modellen via listningarna
    Given a thread where the start email's <rubrik> is "<x=?utf-8?b?TAGGAR?=@x.com>"
    When I fetch the listing row
    Then no field in the row should contain tag characters
    And the row should have suspicious_content that mentions tag characters

    Examples:
      | rubrik      |
      | Message-ID  |
      | In-Reply-To |
      | References  |
