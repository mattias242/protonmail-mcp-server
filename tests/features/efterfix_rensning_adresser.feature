Feature: The address shown is the address the reply goes to
  As a user of an LLM that reads and answers my email
  I want invisible characters in an address never to be removed silently and never to reach the model invisibly,
  but to be shown as visible escape codes and flagged,
  and text in a display name that only looks like an address to be cleaned as ordinary text
  so that what I see reveals exactly what is in the header.

  Scenario: Tag characters in Reply-To are shown as visible codes and flagged
    Given an email with the header "Reply-To: boss<taggar>@company.com"
    When I fetch the email with get_email
    Then reply_to should be "boss[U+E0041][U+E0042]@company.com"
    And the address in addresses should be "boss[U+E0041][U+E0042]@company.com"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address

  Scenario: Tag characters in an address within angle brackets are shown as visible codes
    Given an email with the header "Reply-To: Boss <boss@company.com<taggar>>"
    When I fetch the email with get_email
    Then reply_to should be "Boss <boss@company.com[U+E0041][U+E0042]>"
    And no field in the response should contain invisible characters
    And suspicious_content should mention invisible characters in an address

  Scenario: A word with an at sign in the display name is cleaned as text in get_email
    Given an email with the header "Cc: Bob<rlo>@<lro>x <b@x.se>"
    When I fetch the email with get_email
    Then headers "Cc" should be "Bob@x <b@x.se>"

  Scenario: A word with an at sign in the display name is cleaned as text in list_emails
    Given an email list where one email has the header "From: secure<rlo>@<lro>paypal.com <evil@x.com>"
    When I list the emails with list_emails
    Then from in the list should be "secure@paypal.com <evil@x.com>"

  Scenario: An address with invisible characters is shown with visible codes and flagged in list_emails
    Given an email list where one email has the header "From: Anna <an<zw>na@x.se>"
    When I list the emails with list_emails
    Then from in the list should be "Anna <an[U+200B]na@x.se>"
    And the row in the list should have suspicious_content that mentions invisible characters in an address

  Scenario: An ordinary email in the list has no suspicious_content
    Given an email list where one email has the header "From: Anna Svensson <anna@x.se>"
    When I list the emails with list_emails
    Then the row in the list should lack suspicious_content
