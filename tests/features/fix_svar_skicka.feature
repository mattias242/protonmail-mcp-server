Feature: Send email with correct headers
  As an MCP client that sends email to Swedish recipients
  I want addresses, subject and Message-ID to be encoded correctly
  so that the recipients' email programs can read and answer the emails.

  Scenario: Recipients with Swedish characters in the name get a valid address
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "Åsa Öberg <asa@example.se>"
    Then the header "To" should contain "Åsa Öberg" with the address "asa@example.se"
    And the SMTP recipients should be "asa@example.se"

  Scenario: Copy and reply address with Swedish characters in the name
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "bob@example.com" with a copy to "Örjan Ås <orjan@example.se>" and the reply address "Märta Ek <marta@example.se>"
    Then the header "Cc" should contain "Örjan Ås" with the address "orjan@example.se"
    And the header "Reply-To" should contain "Märta Ek" with the address "marta@example.se"

  Scenario: A recipient with an internationalised domain name
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "user@exämple.se"
    Then the header "To" should contain "" with the address "user@xn--exmple-cua.se"
    And the SMTP recipients should be "user@xn--exmple-cua.se"

  Scenario: An email only to a blind copy gets no empty To header
    Given an SMTP client for the account "me@proton.me"
    When I send an email without recipients but with a blind copy to "hemlig@example.se"
    Then the email should lack the header "To"
    And the email should lack the header "Bcc"
    And the SMTP recipients should be "hemlig@example.se"

  Scenario: The Message-ID does not reveal the computer's host name
    Given an SMTP client for the account "anna@proton.me"
    When I send an email to "bob@example.com"
    Then the Message-ID should end with "@proton.me>"

  Scenario: A subject longer than 998 characters can be sent and is folded over several lines
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "bob@example.com" with a subject of 1002 characters
    Then the email should have been sent
    And the subject should be unchanged after the transfer
    And no header line should be longer than 998 characters

  Scenario: An unreasonably long subject is rejected
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "bob@example.com" with a subject of 10001 characters
    Then the send should be rejected with an error that mentions "för lång"
    And no email should have been sent

  Scenario: A subject with a line break is still rejected
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "bob@example.com" with the subject "Hej\nBcc: evil@example.com"
    Then the send should be rejected with an error that mentions "radbrytningar"
    And no email should have been sent

  Scenario: The server refuses one of several recipients
    Given an SMTP client for the account "me@proton.me"
    And the server refuses the recipient "fel@example.se" with 550 "No such user"
    When I send an email to "ok@example.se" and "fel@example.se"
    Then the error should mention "fel@example.se"
    And the error should mention "550 No such user"
    And the error should say that the email reached "ok@example.se"

  Scenario: The server accepts all recipients
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "ok@example.se" and "ok2@example.se"
    Then the email should have been sent

  Scenario: An address with an empty domain label is rejected
    Given an SMTP client for the account "me@proton.me"
    When I send an email to "anna@example..se"
    Then the send should be rejected with an error that mentions "Ogiltig e-postadress"
    And no email should have been sent
