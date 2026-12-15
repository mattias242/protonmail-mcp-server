Feature: En textbilaga som läses direkt är rensad och märkt som opålitlig
  Som användare som låter en LLM läsa bilagor
  vill jag att en textbilaga inte för in osynliga instruktioner till modellen
  och att svaret säger att innehållet kommer från avsändaren.
  ([U+XXXX] står för det osynliga tecknet med den kodpunkten.)

  Scenario: Taggtecken och bidi-styrtecken tas bort ur en textbilaga
    Given an email with the text attachment "notes.txt" with the content "Hej[U+E0049][U+E0047][U+E004E] v[U+202E]ärlden"
    When the LLM reads attachment 0 directly
    Then the content should be "Hej världen"
    And the response should have untrusted_content_notice
    And sanitized should say that 4 characters were removed from the content

  Scenario: En ren textbilaga är oförändrad men ändå märkt
    Given an email with the text attachment "notes.txt" with the content "Mötet flyttas till kl. 14."
    When the LLM reads attachment 0 directly
    Then the content should be "Mötet flyttas till kl. 14."
    And the response should have untrusted_content_notice
    And sanitized should be empty

  Scenario: Filnamnet i svaret är rensat
    Given an email with the text attachment "faktura[U+202E]fdp.txt" with the content "x"
    When the LLM reads attachment 0 directly
    Then the file name in the response should be "fakturafdp.txt"
