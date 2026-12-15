Feature: Brödtext och bilagor i hämtade mejl
  Som en MCP-klient
  vill jag få brödtext och bilagor som hör till rätt meddelande och i rimlig storlek
  så att svaret går att läsa och inte spräcker min kontext.

  Scenario: Stort HTML-nyhetsbrev med förvalda parametrar
    Given a multipart/alternative email with 200000 characters of HTML
    When I fetch the email with get_email with default parameters
    Then body_html should be missing
    And body_plain should be at most 600 characters

  Scenario: Hela HTML:en går att få med body_format full
    Given a multipart/alternative email with 200000 characters of HTML
    When I fetch the email with get_email and body_format "full"
    Then body_html should be at least 200000 characters

  Scenario: Vidarebefordrat mejl blandas inte in i ytterbrevet
    Given an HTML email with an attached forwarded email that has an attachment of its own
    When I fetch the email with get_email and body_format "full"
    Then body_plain should not contain "Inre text"
    And body_html should contain "Yttre text"
    And the attachments should be exactly "message/rfc822"

  Scenario: Bilaga märkt inline med filnamn listas som bilaga
    Given an email with the body "Se fakturan" and a PDF marked "inline; filename=\"faktura.pdf\""
    When I fetch the email with get_email with default parameters
    Then the attachments' file names should be "faktura.pdf"
    And body_plain should contain "Se fakturan"

  Scenario: Bilaga med versaler i dispositionen tar inte över brödtexten
    Given an email with the body "Riktig text" and a text attachment marked "ATTACHMENT; filename=\"logg.txt\""
    When I fetch the email with get_email with default parameters
    Then the attachments' file names should be "logg.txt"
    And body_plain should contain "Riktig text"
    And body_plain should not contain "loggrad"

  Scenario: Mejl som bara består av en PDF från en skanner
    Given an email that is only a PDF
    When I fetch the email with get_email with default parameters
    Then body_plain should be empty
    And the attachments should be exactly "application/pdf"

  Scenario: HTML uppdelad runt en inline-bild (Apple Mail)
    Given a multipart/mixed email with the HTML parts "Del 1" and "Del 2" around an image
    When I fetch the email with get_email and body_format "full"
    Then body_html should contain "Del 1"
    And body_html should contain "Del 2"

  Scenario: HTML-brev utan textdel blir läsbar text
    Given an HTML email without a text part with a style sheet, entities and paragraphs
    When I fetch the email with get_email with default parameters
    Then body_plain should contain "Hej & välkommen"
    And body_plain should not contain "color"
    And body_plain should not contain "&amp;"
    And "Rad 1" and "Rad 2" should be on different lines in body_plain

  Scenario: Citat i ett HTML-svar tas bort i stripped-läget
    Given an HTML email without a text part with the reply "Mitt svar" and the quote "Gammal text"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "Mitt svar"
    And body_plain should not contain "Gammal text"

  Scenario: Utskick med en tom textdel och riktig HTML
    Given a multipart/alternative email with the text part " " and the HTML part "<p>Riktigt innehåll</p>"
    When I fetch the email with get_email with default parameters
    Then body_plain should contain "Riktigt innehåll"

  Scenario: Okänt body_format ger ett tydligt fel
    Given a multipart/alternative email with 2000 characters of HTML
    When I try to fetch the email with body_format "html"
    Then the call should be rejected with an error that mentions "body_format"

  Scenario: Negativ max_length ger ett tydligt fel
    Given a multipart/alternative email with 2000 characters of HTML
    When I try to fetch the email with max_length -5
    Then the call should be rejected with an error that mentions "max_length"

  Scenario: En avskiljarrad "--" kapar inte resten av texten i stripped-läget
    Given a text email with the lines "Agenda", "--" and "punkt 1"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "punkt 1"

  Scenario: Signaturen efter "-- " tas bort i stripped-läget
    Given a text email with the lines "Hej", "-- " and "Anna Andersson"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "Hej"
    And body_plain should not contain "Anna Andersson"
