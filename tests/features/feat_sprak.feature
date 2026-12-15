Feature: Language in what the client shows (PROTONMAIL_LANGUAGE)
  As a user who does not read Swedish
  I want to see the tools' titles and descriptions in English in the client,
  so that I understand what a tool is about to do before I approve the call.

  Scenario: The default language is Swedish
    Given the server runs without a language setting
    When the client lists the tools
    Then the tool "move_email" should have the title "Flytta mejl"
    And the annotation for "move_email" should have the title "Flytta mejl"

  Scenario: In English the tools get an English title and description
    Given the server runs with the language "en"
    When the client lists the tools
    Then the tool "move_email" should have the title "Move email"
    And the annotation for "move_email" should have the title "Move email"
    And the description of "delete_email" should start with "Delete an email by moving it to the trash"
    And no tool should have been renamed

  Scenario: In English the parameter descriptions are English
    Given the server runs with the language "en"
    When the client lists the tools
    Then the parameter "uid" in "mark_email_read" should be described with "or a list of up to 100 UIDs"

  Scenario: In English the prompts get English titles but keep their names
    Given the server runs with the language "en"
    When the client lists the prompts
    Then the prompt "sammanfatta_olasta" should have the title "Summarise unread emails"
    And the argument "mailbox" in "sammanfatta_olasta" should be described with "Folder name"

  Scenario: In English the resources and resource templates get English titles
    Given the server runs with the language "en"
    When the client lists the resources
    Then the resource "mailboxes://" should have the title "Folders and labels"
    And the resource template "email://{mailbox}/{uid}" should have the title "Email (text)"

  Scenario: A translation that has not followed a changed Swedish text is not used
    Given the server runs with the language "en"
    And the Swedish description of "move_email" has changed since the translation
    When the client lists the tools
    Then the tool "move_email" should have the title "Flytta mejl"
    And the tool "delete_email" should have the title "Delete email"
