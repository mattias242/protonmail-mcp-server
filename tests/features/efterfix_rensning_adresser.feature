Feature: Adressen som visas är adressen som svaret går till
  Som användare av en LLM som läser och besvarar min e-post
  vill jag att osynliga tecken i en adress aldrig tas bort tyst och aldrig når modellen osynliga,
  utan visas som synliga escape-koder och flaggas,
  och att text som bara ser ut som en adress i ett visningsnamn rensas som vanlig text
  så att det jag ser avslöjar exakt vad som står i rubriken.

  Scenario: Taggtecken i Reply-To visas som synliga koder och flaggas
    Given an email with the header "Reply-To: boss<taggar>@company.com"
    When I fetch the email with get_email
    Then reply_to should be "boss[U+E0041][U+E0042]@company.com"
    And the address in addresses should be "boss[U+E0041][U+E0042]@company.com"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address

  Scenario: Taggtecken i en adress inom vinkelparenteser visas som synliga koder
    Given an email with the header "Reply-To: Boss <boss@company.com<taggar>>"
    When I fetch the email with get_email
    Then reply_to should be "Boss <boss@company.com[U+E0041][U+E0042]>"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address

  Scenario: Ett ord med snabel-a i visningsnamnet rensas som text i get_email
    Given an email with the header "Cc: Bob<rlo>@<lro>x <b@x.se>"
    When I fetch the email with get_email
    Then headers "Cc" should be "Bob@x <b@x.se>"

  Scenario: Ett ord med snabel-a i visningsnamnet rensas som text i list_emails
    Given an email list where one email has the header "From: secure<rlo>@<lro>paypal.com <evil@x.com>"
    When I list the emails with list_emails
    Then from in the list should be "secure@paypal.com <evil@x.com>"

  Scenario: En adress med osynliga tecken visas med synliga koder och flaggas i list_emails
    Given an email list where one email has the header "From: Anna <an<zw>na@x.se>"
    When I list the emails with list_emails
    Then from in the list should be "Anna <an[U+200B]na@x.se>"
    And the row in the list should have suspicious_content that mentions invisible characters in an address

  Scenario: Ett vanligt mejl i listan har ingen suspicious_content
    Given an email list where one email has the header "From: Anna Svensson <anna@x.se>"
    When I list the emails with list_emails
    Then the row in the list should lack suspicious_content
