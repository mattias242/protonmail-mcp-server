Feature: Flytta ett mejl utan att röra andra mejl
  Som en MCP-klient
  vill jag kunna flytta ett enskilt mejl mellan mappar
  utan att andra mejl i mappen påverkas eller att något raderas av misstag.

  Scenario: Flytt till en mapp görs med UID MOVE och bara på det mejlet
    Given the email with UID "42" is in "INBOX"
    When I move the email with UID "42" from "INBOX" to "Archive"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Archive""
    And Bridge should not have received "EXPUNGE"
    And Bridge should not have received "UID STORE"

  # Att mejlet då ligger kvar i Inkorgen bygger på Bridges källkod (rapport-proton N2);
  # låtsas-Bridgen modellerar inte det, så scenariot kontrollerar bara kommandot.
  Scenario: Flytt till en etikett görs med UID MOVE och utan EXPUNGE
    Given the email with UID "42" is in "INBOX"
    When I move the email with UID "42" from "INBOX" to "Labels/Kvitton"
    Then the tool should answer that it succeeded
    And Bridge should have received "UID MOVE" with "42 "Labels/Kvitton""
    And Bridge should not have received "EXPUNGE"

  Scenario: Flytt till samma mapp avvisas eftersom Bridge då raderar mejlet i Trash
    Given the email with UID "7" is in "Trash"
    When I move the email with UID "7" from "Trash" to "Trash"
    Then the tool should give an error that mentions "samma mapp"
    And Bridge should not have received any write command

  Scenario: Flytt till papperskorgen från en etikett avvisas
    Given the email with UID "7" is in "Starred"
    When I move the email with UID "7" from "Starred" to "Trash"
    Then the tool should give an error that mentions "redan ligga i Trash"
    And Bridge should not have received any write command

  Scenario: Flytt från All Mail avvisas med en begriplig förklaring
    Given the email with UID "7" is in "All Mail"
    When I move the email with UID "7" from "All Mail" to "Archive"
    Then the tool should give an error that mentions "All Mail"
    And Bridge should not have received any write command

  Scenario: Ett UID som inte finns i källmappen ger fel i stället för "lyckades"
    When I move the email with UID "99999" from "INBOX" to "Archive"
    Then the tool should give an error that mentions "Inget meddelande med UID 99999 i INBOX"
    And Bridge should not have received any write command

  Scenario: Om Bridge nekar flytten får klienten veta varför
    Given the email with UID "42" is in "INBOX"
    And Bridge refuses MOVE with "operation not allowed"
    When I move the email with UID "42" from "INBOX" to "Archive"
    Then the tool should give an error that mentions "operation not allowed"
