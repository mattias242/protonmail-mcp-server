Feature: update_draft shows cleaned names of the attachments that are kept
  As a user who lets an LLM change a forward draft
  I want the attachment names in the response to be cleaned of invisible characters
  so that a name like "faktura<RLO>fdp.exe" does not mislead the model,
  while the attachment itself is kept unchanged.
  ([U+XXXX] stands for the invisible character with that code point.)

  Scenario: Attachment names with bidi and tag characters are cleaned in kept_attachments
    Given a draft in Drafts with the attachment "faktura[U+202E]fdp.exe[U+E0049][U+E0047]"
    When the LLM replaces the draft with update_draft
    Then kept_attachments should be "fakturafdp.exe"
    And the attachment in the new draft should keep its original name
