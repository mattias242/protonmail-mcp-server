Feature: A text attachment read directly is cleaned and marked as untrusted
  As a user who lets an LLM read attachments
  I want a text attachment not to bring invisible instructions to the model
  and the response to say that the content comes from the sender.
  ([U+XXXX] stands for the invisible character with that code point.)

  Scenario: Tag characters and bidi control characters are removed from a text attachment
    Given an email with the text attachment "notes.txt" with the content "Hej[U+E0049][U+E0047][U+E004E] v[U+202E]ärlden"
    When the LLM reads attachment 0 directly
    Then the content should be "Hej världen"
    And the response should have untrusted_content_notice
    And sanitized should say that 4 characters were removed from the content

  Scenario: A clean text attachment is unchanged but still marked
    Given an email with the text attachment "notes.txt" with the content "Mötet flyttas till kl. 14."
    When the LLM reads attachment 0 directly
    Then the content should be "Mötet flyttas till kl. 14."
    And the response should have untrusted_content_notice
    And sanitized should be empty

  Scenario: The file name in the response is cleaned
    Given an email with the text attachment "faktura[U+202E]fdp.txt" with the content "x"
    When the LLM reads attachment 0 directly
    Then the file name in the response should be "fakturafdp.txt"
