Feature: Flytt till Starred hänvisar till flag_email
  Som en MCP-klient
  vill jag få veta vilket verktyg som stjärnmärker
  när jag försöker flytta ett mejl till Starred.

  Scenario: Flytt av ett mejl till Starred avvisas med hänvisning till flag_email
    Given the emails with UID "3" are in "INBOX"
    When I move the email with UID "3" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any command

  Scenario: Flytt av flera mejl till Starred avvisas likadant
    Given the emails with UID "3, 4" are in "INBOX"
    When I move the UID list "3, 4" from "INBOX" to "Starred"
    Then the tool should give an error that mentions "flag_email"
    And Bridge should not have received any command
