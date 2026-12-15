Feature: get_email_headers använder samma nycklar som get_email
  Som en MCP-klient
  vill jag läsa message_id och reply_to med samma namn i båda verktygen
  eftersom verktygsbeskrivningen lovar de namnen och ett fel namn ger ett tomt värde.

  Scenario: Headers med bindestreck returneras med understreck
    Given the email with UID "7" in "Archive" has Message-ID "<abc@ex.se>" and Reply-To "svar@ex.se"
    When I fetch the headers for the email with UID "7" in "Archive"
    Then the response should have message_id "<abc@ex.se>"
    And the response should have reply_to "svar@ex.se"
    And no keys in the response should contain hyphens
