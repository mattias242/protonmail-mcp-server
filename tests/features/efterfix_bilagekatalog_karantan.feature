Feature: Sparade bilagor karantänmärks på macOS
  Som macOS-användare som öppnar bilagor som get_attachment har sparat
  vill jag att filerna märks com.apple.quarantine precis som i Mail och Safari
  så att Gatekeeper och Terminal varnar innan en .terminal-fil eller en app ur en zip körs.

  Scenario: En sparad bilaga får karantänmärkning på macOS
    Given the server runs on macOS
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the saved file should have a quarantine mark from "protonmail-mcp"
    And the mark should have the flags "0083" and the current time

  Scenario: På andra plattformar sparas bilagan utan märkning
    Given the server runs on Linux
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the attachment should have been saved
    And no quarantine mark should have been attempted

  Scenario: Om märkningen misslyckas sparas bilagan ändå, med en varning i loggen
    Given the server runs on macOS
    And the quarantine mark cannot be set
    And an empty attachment directory for quarantine
    When the attachment "Faktura.terminal" is saved
    Then the attachment should have been saved
    And the log should warn that the quarantine mark failed
