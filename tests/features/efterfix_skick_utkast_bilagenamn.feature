Feature: update_draft visar rensade namn på bilagorna som följer med
  Som användare som låter en LLM ändra ett vidarebefordringsutkast
  vill jag att bilagenamnen i svaret är rensade från osynliga tecken
  så att ett namn som "faktura<RLO>fdp.exe" inte vilseleder modellen,
  medan själva bilagan följer med oförändrad.
  ([U+XXXX] står för det osynliga tecknet med den kodpunkten.)

  Scenario: Bilagenamn med bidi- och taggtecken rensas i kept_attachments
    Given a draft in Drafts with the attachment "faktura[U+202E]fdp.exe[U+E0049][U+E0047]"
    When the LLM replaces the draft with update_draft
    Then kept_attachments should be "fakturafdp.exe"
    And the attachment in the new draft should keep its original name
