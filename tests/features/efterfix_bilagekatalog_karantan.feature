Feature: Saved attachments are quarantined on macOS
  As a macOS user who opens attachments that get_attachment has saved
  I want the files marked com.apple.quarantine just as in Mail and Safari
  so that Gatekeeper and Terminal warn before a .terminal file or an app from a zip runs.

  Scenario: A saved attachment gets the quarantine mark on macOS
    Given the server runs on macOS
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the saved file should have a quarantine mark from "protonmail-mcp"
    And the mark should have the flags "0083" and the current time

  Scenario: On other platforms the attachment is saved without a mark
    Given the server runs on Linux
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the attachment should have been saved
    And no quarantine mark should have been attempted

  Scenario: If the marking fails the attachment is saved anyway, with a warning in the log
    Given the server runs on macOS
    And the quarantine mark cannot be set
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the attachment should have been saved
    And the log should warn that the quarantine mark failed
