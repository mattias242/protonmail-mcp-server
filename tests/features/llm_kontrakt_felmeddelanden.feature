Feature: Begripliga och handlingsbara felmeddelanden
  Som modell som använder verktygen
  vill jag få fel på svenska som säger vad som gick fel och vad jag kan göra
  i stället för interna undantag och stackspår.

  Scenario: Ett ogiltigt värde ger felets egen text
    Given Bridge rejects the call with the error "Ogiltigt UID: 'abc'"
    When I call list_mailboxes
    Then the call should fail with the text "Ogiltigt UID: 'abc'"
    And the error should not contain any stack trace

  Scenario Outline: Bridge går inte att nå
    Given the connection to Bridge fails with <fel>
    When I call list_mailboxes
    Then the call should fail with the text "Kan inte nå ProtonMail Bridge"
    And the error should ask whether Bridge is running
    And the error should not contain any stack trace

    Examples:
      | fel                  |
      | anslutning nekad     |
      | timeout              |
      | avbruten anslutning  |
      | aioimaplib-protokoll |

  Scenario: Fel användarnamn eller Bridge-lösenord vid läsning
    Given Bridge refuses the login over IMAP
    When I call list_mailboxes
    Then the call should fail with the text "PROTONMAIL_USERNAME"
    And the error should mention the Bridge password

  Scenario: Fel användarnamn eller Bridge-lösenord vid skick
    Given Bridge refuses the login over SMTP
    When I send a message to "anna@example.com"
    Then the call should fail with the text "PROTONMAIL_USERNAME"
    And the error should mention the Bridge password

  Scenario: Servern vägrar några av mottagarna
    Given the server delivers to "anna@example.com" but refuses "okand@example.com"
    When I send a message to "anna@example.com" and "okand@example.com"
    Then the call should fail with the text "anna@example.com"
    And the error should mention that "okand@example.com" did not get the email
    And the error should say that the email must not be resent to everyone

  Scenario: Anslutningen bryts när ett mejl skickas
    Given the connection breaks when the email is sent
    When I send a message to "anna@example.com"
    Then the call should fail with the text "Kan inte nå ProtonMail Bridge"
    And the error should say that the email may have been sent and that Sent should be checked

  Scenario: Ett oväntat internt fel
    Given an unexpected internal error with the text "intern detalj" occurs
    When I call list_mailboxes
    Then the call should fail with the text "Oväntat fel"
    And the error should not contain the text "intern detalj"
    And the error should be logged to stderr with a stack trace
