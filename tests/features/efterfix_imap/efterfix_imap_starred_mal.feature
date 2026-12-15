Feature: Starred är inget mål för move_email
  Som användare av move_email
  vill jag inte förlora ett mejl ur Inkorgen när jag försöker stjärnmärka det,
  eftersom Bridge räknar Starred som en systemmapp och tar bort mejlet ur källmappen.

  Scenario: Flytt till Starred avvisas med en hänvisning till \Flagged
    Given the email with UID "3" is in "INBOX"
    When I move the email with UID "3" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "\Flagged"
    And Bridge should not have received any command

  Scenario: Skiftläget spelar ingen roll
    Given the email with UID "3" is in "Archive"
    When I move the email with UID "3" from "Archive" to "starred"
    Then the tool should give an error that mentions "Starred"
    And Bridge should not have received any command

  Scenario: Flytt från Starred till en mapp fungerar som förut
    Given the email with UID "3" is in "Starred"
    When I move the email with UID "3" from "Starred" to "Archive"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "3 "Archive""
