Feature: Ett mejl som redan ligger i papperskorgen raderas aldrig permanent av misstag
  Som en MCP-klient
  vill jag att delete_email och move_email till Trash lämnar ett mejl orört när det redan ligger i Trash,
  eftersom Bridge annars raderar det permanent. Ett mejl till sig själv är ETT Proton-mejl som syns i både
  INBOX och Sent, och Bridges Sent-vy visar det i 20–40 s efter att det flyttats till Trash.

  Scenario: Sent-kopian av ett mejl till sig själv tas bort strax efter INBOX-kopian
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    When I delete the email with UID "10" in "INBOX"
    And I delete the email with UID "20" in "Sent"
    Then the tool should answer that UID "20" succeeded with the explanation "ligger redan i papperskorgen"
    And the email "<sjalv@x>" should still be in "Trash"
    And Bridge should not have received any move from "Sent"

  Scenario: Massradering där ett av mejlen redan ligger i papperskorgen
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    And the email "<annat@x>" is in "Sent" with UID "21"
    When I delete the email with UID "10" in "INBOX"
    And I delete the UID list "20, 21" in "Sent"
    Then the bulk response should have UID "20, 21" as successful and an explanation that mentions UID "20"
    And the email "<sjalv@x>" should still be in "Trash"
    And the email "<annat@x>" should be in "Trash"
    And Bridge should have received exactly one search in "Trash"

  Scenario: move_email till Trash av ett mejl som redan ligger där
    Given the email "<sjalv@x>" to myself is in "INBOX" with UID "10" and in "Sent" with UID "20"
    When I delete the email with UID "10" in "INBOX"
    And I move the email with UID "20" in "Sent" to "Trash"
    Then the tool should answer that UID "20" succeeded with the explanation "ligger redan i papperskorgen"
    And the email "<sjalv@x>" should still be in "Trash"

  Scenario: Ett vanligt mejl flyttas till papperskorgen som förut
    Given the email "<annat@x>" is in "Sent" with UID "21"
    When I delete the email with UID "21" in "Sent"
    Then the tool should answer True
    And the email "<annat@x>" should be in "Trash"

  Scenario: Ett mejl utan Message-ID flyttas som förut
    Given an email without Message-ID is in "INBOX" with UID "30"
    When I delete the email with UID "30" in "INBOX"
    Then the tool should answer True
    And Bridge should not have searched in "Trash"
