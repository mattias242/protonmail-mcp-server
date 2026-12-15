Feature: Språk i det klienten visar (PROTONMAIL_LANGUAGE)
  Som användare som inte läser svenska
  vill jag se verktygens titlar och beskrivningar på engelska i klienten,
  så att jag förstår vad ett verktyg tänker göra innan jag godkänner anropet.

  Scenario: Standardspråket är svenska
    Given the server runs without a language setting
    When the client lists the tools
    Then the tool "move_email" should have the title "Flytta mejl"
    And the annotation for "move_email" should have the title "Flytta mejl"

  Scenario: På engelska får verktygen engelsk titel och beskrivning
    Given the server runs with the language "en"
    When the client lists the tools
    Then the tool "move_email" should have the title "Move email"
    And the annotation for "move_email" should have the title "Move email"
    And the description of "delete_email" should start with "Delete an email by moving it to the trash"
    And no tool should have been renamed

  Scenario: På engelska är parameterbeskrivningarna engelska
    Given the server runs with the language "en"
    When the client lists the tools
    Then the parameter "uid" in "mark_email_read" should be described with "or a list of up to 100 UIDs"

  Scenario: På engelska får promptarna engelska titlar men behåller sina namn
    Given the server runs with the language "en"
    When the client lists the prompts
    Then the prompt "sammanfatta_olasta" should have the title "Summarise unread emails"
    And the argument "mailbox" in "sammanfatta_olasta" should be described with "Folder name"

  Scenario: På engelska får resurserna och resursmallarna engelska titlar
    Given the server runs with the language "en"
    When the client lists the resources
    Then the resource "mailboxes://" should have the title "Folders and labels"
    And the resource template "email://{mailbox}/{uid}" should have the title "Email (text)"

  Scenario: En översättning som inte följt med en ändrad svensk text används inte
    Given the server runs with the language "en"
    And the Swedish description of "move_email" has changed since the translation
    When the client lists the tools
    Then the tool "move_email" should have the title "Flytta mejl"
    And the tool "delete_email" should have the title "Delete email"
