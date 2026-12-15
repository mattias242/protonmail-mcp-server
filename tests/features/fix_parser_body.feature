Feature: Body and attachments in fetched emails
  As an MCP client
  I want a body and attachments that belong to the right message and in a reasonable size
  so that the response can be read and does not blow my context.

  Scenario: A large HTML newsletter with the default parameters
    Given a multipart/alternative email with 200000 characters of HTML
    When I fetch the email with get_email with default parameters
    Then body_html should be missing
    And body_plain should be at most 600 characters

  Scenario: The whole HTML can be had with body_format full
    Given a multipart/alternative email with 200000 characters of HTML
    When I fetch the email with get_email and body_format "full"
    Then body_html should be at least 200000 characters

  Scenario: A forwarded email is not mixed into the outer email
    Given an HTML email with an attached forwarded email that has an attachment of its own
    When I fetch the email with get_email and body_format "full"
    Then body_plain should not contain "Inre text"
    And body_html should contain "Yttre text"
    And the attachments should be exactly "message/rfc822"

  Scenario: An attachment marked inline with a file name is listed as an attachment
    Given an email with the body "Se fakturan" and a PDF marked "inline; filename=\"faktura.pdf\""
    When I fetch the email with get_email with default parameters
    Then the attachments' file names should be "faktura.pdf"
    And body_plain should contain "Se fakturan"

  Scenario: An attachment with capitals in the disposition does not take over the body
    Given an email with the body "Riktig text" and a text attachment marked "ATTACHMENT; filename=\"logg.txt\""
    When I fetch the email with get_email with default parameters
    Then the attachments' file names should be "logg.txt"
    And body_plain should contain "Riktig text"
    And body_plain should not contain "loggrad"

  Scenario: An email that consists only of a PDF from a scanner
    Given an email that is only a PDF
    When I fetch the email with get_email with default parameters
    Then body_plain should be empty
    And the attachments should be exactly "application/pdf"

  Scenario: HTML split around an inline image (Apple Mail)
    Given a multipart/mixed email with the HTML parts "Del 1" and "Del 2" around an image
    When I fetch the email with get_email and body_format "full"
    Then body_html should contain "Del 1"
    And body_html should contain "Del 2"

  Scenario: An HTML email without a text part becomes readable text
    Given an HTML email without a text part with a style sheet, entities and paragraphs
    When I fetch the email with get_email with default parameters
    Then body_plain should contain "Hej & välkommen"
    And body_plain should not contain "color"
    And body_plain should not contain "&amp;"
    And "Rad 1" and "Rad 2" should be on different lines in body_plain

  Scenario: Quotes in an HTML reply are removed in stripped mode
    Given an HTML email without a text part with the reply "Mitt svar" and the quote "Gammal text"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "Mitt svar"
    And body_plain should not contain "Gammal text"

  Scenario: A mailing with an empty text part and real HTML
    Given a multipart/alternative email with the text part " " and the HTML part "<p>Riktigt innehåll</p>"
    When I fetch the email with get_email with default parameters
    Then body_plain should contain "Riktigt innehåll"

  Scenario: An unknown body_format gives a clear error
    Given a multipart/alternative email with 2000 characters of HTML
    When I try to fetch the email with body_format "html"
    Then the call should be rejected with an error that mentions "body_format"

  Scenario: A negative max_length gives a clear error
    Given a multipart/alternative email with 2000 characters of HTML
    When I try to fetch the email with max_length -5
    Then the call should be rejected with an error that mentions "max_length"

  Scenario: A separator line "--" does not cut the rest of the text in stripped mode
    Given a text email with the lines "Agenda", "--" and "punkt 1"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "punkt 1"

  Scenario: The signature after "-- " is removed in stripped mode
    Given a text email with the lines "Hej", "-- " and "Anna Andersson"
    When I fetch the email with get_email and body_format "stripped"
    Then body_plain should contain "Hej"
    And body_plain should not contain "Anna Andersson"
