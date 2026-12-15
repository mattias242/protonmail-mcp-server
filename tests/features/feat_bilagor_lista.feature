Feature: Bilagor i ett mejl har index och kan plockas ut
  Som MCP-klient som läser ett mejl med get_email
  vill jag att varje bilaga har ett index och en stabil identifierare
  så att jag kan hämta exakt den bilaga jag ser i listan.

  Scenario: Varje bilaga får ett index och ett MIME-delnummer
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When the email is parsed
    Then the attachments should have the indexes 0, 1
    And the attachment with index 0 should have the part number "2"
    And the attachment with index 1 should have the part number "3"

  Scenario: Bilagans innehåll plockas ut med samma index som i listan
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When attachment 1 is extracted from the raw email
    Then the extracted attachment should be called "b.png" with the type "image/png"
    And the content should be the attachment's original bytes
    And the size should match the list in get_email

  Scenario: Ett bifogat mejl plockas ut som hela meddelandet
    Given an email with an attached email with the subject "Inre"
    When attachment 0 is extracted from the raw email
    Then the extracted attachment should have the type "message/rfc822"
    And the content should be an email with the subject "Inre"
    And the size should match the list in get_email

  Scenario: Ett index utanför listan ger ett fel som anger antalet bilagor
    Given an email with a body and the attachments "a.pdf" and "b.png"
    When attachment 2 is extracted from the raw email
    Then the extraction should be rejected with an error that mentions "2 bilagor"
