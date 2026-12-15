Feature: get_email_headers rensar och märker rubrikerna
  Som användare av en LLM som läser min e-post
  vill jag att även det snabba rubrikverktyget rensar osynliga tecken och märker innehållet som opålitligt
  så att en avsändare inte kan nå modellen med dolda instruktioner via rubrikerna.

  Scenario: Taggtecken i ett ämne med rå UTF-8 tas bort och flaggas
    Given an email whose headers are "Subject: hej <taggar>"
    When I fetch the headers with get_email_headers
    Then the header subject should be "hej"
    And no field in the response should contain invisible characters
    And sanitized should count subject
    And suspicious_content should mention tag characters
    And the response should have untrusted_content_notice

  Scenario: Ett RFC 2047-ord utan dolda tecken står kvar okodat
    Given an email whose headers are "Subject: =?UTF-8?B?w4RyZW5kZQ==?="
    When I fetch the headers with get_email_headers
    Then the header subject should be "=?UTF-8?B?w4RyZW5kZQ==?="
    And suspicious_content should be empty

  Scenario: Ett RFC 2047-ord som avkodat har dolda tecken visas avkodat och rensat
    Given an email whose headers are "Subject: =?utf-8?b?<base64 för 'Hej' och taggtecken>?="
    When I fetch the headers with get_email_headers
    Then the header subject should be "Hej"
    And no field in the response should contain invisible characters
    And suspicious_content should mention tag characters

  Scenario: Message-ID med taggtecken visas bara som ASCII-msg-id
    Given an email whose headers are "Message-ID: <a<taggar>@x> <ok@x>"
    When I fetch the headers with get_email_headers
    Then the header message_id should be "<ok@x>"
    And no field in the response should contain invisible characters

  Scenario: Bidi i ett visningsnamn tas bort men osynliga tecken i adressen synliggörs
    Given an email whose headers are "From: Anna<rlo> <an<zw>na@x.se>"
    When I fetch the headers with get_email_headers
    Then the header from should be "Anna <an[U+200B]na@x.se>"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address
