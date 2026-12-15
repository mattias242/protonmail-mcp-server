Feature: Granskningslogg över skick och ändringar
  Som användare som låter en LLM arbeta med mitt konto
  vill jag i efterhand kunna se vad som skickades och ändrades, och när,
  utan att loggen själv läcker innehållet i mina mejl eller lösenordet.
  Raden på stderr (som klienten ofta sparar i sin loggfil) har bara antalet
  mottagare; adresserna — även Bcc — finns bara i den uttryckliga granskningsfilen.

  Scenario: Ett skick loggas som en JSON-rad utan ämne, brödtext eller lösenord
    Given an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hemligt ämne" and the text "Hemlig text"
    Then the audit log should have a line with the action "send" and the result "ok"
    And the line should have the recipient count 1 but not the address "anna@exempel.se", and the email's Message-ID
    And the line should not contain "Hemligt ämne", "Hemlig text" or the password

  Scenario: Ett vägrat skick loggas med resultatet fel
    Given an SMTP client for an account with the setting "allowed_recipients" set to "@exempel.se"
    When the code sends an email to "ond@annat.se" with the subject "Hej" and the text "Hej"
    Then the audit log should have a line with the action "send" and the result "error"
    And the line should have the recipient count 1 but not the address "ond@annat.se"

  Scenario: En flytt via ett verktyg loggas med verktyg, mapp och UID
    Given Bridge has the emails with UID "5" in every mailbox
    When the LLM moves UID "5" in "INBOX" to "Archive"
    Then the audit log should have a line with the action "move_message" and the result "ok"
    And the line should have the tool "move_email", the mailbox "INBOX" and the UIDs "5"

  Scenario: En massflytt där ett mejl saknas loggas med vilka som lyckades
    Given Bridge has the emails with UID "5" in every mailbox
    When the code moves the UIDs "5,6" in "INBOX" to "Archive" with a bulk move
    Then the audit log should have a line with the action "move" and the result "error"
    And the line should say that UID "5" succeeded and UID "6" failed

  Scenario: Ett verktyg som vägras av skrivskyddet loggas
    Given the server runs with the setting "read_only" set to "true"
    When the LLM calls the tool "delete_email"
    Then the audit log should have a line with the action "tool_call" and the result "error"
    And the line should have the tool "delete_email"

  Scenario: Med PROTONMAIL_AUDIT_LOG skrivs raderna även till en fil som bara ägaren kan läsa
    Given the audit log is to be written to a file that does not exist yet
    And an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hej" and the text "Hej"
    Then the file should have mode 0600
    And the file should contain a JSON line with the action "send"
    And the file's line should have the recipients "anna@exempel.se"

  Scenario: Granskningsloggen skrivs aldrig genom en symlänk
    Given the audit log is to be written to a symlink that points to another file
    And an SMTP client for an account without limits
    When the code sends an email to "anna@exempel.se" with the subject "Hej" and the text "Hej"
    Then the email should have been sent to "anna@exempel.se"
    And the file the symlink points to should be untouched
    And a warning about the audit log should have been logged
