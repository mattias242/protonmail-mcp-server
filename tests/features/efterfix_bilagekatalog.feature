Feature: Bilagekatalogen går inte att kapa
  Som användare som låter en AI-klient skicka filer ur bilagekatalogen
  vill jag att katalogen inte kan bytas ut mot en symlänk eller delas med andra
  så att en uppackad zip eller en prompt-injektion inte kan få mina nycklar skickade.

  Background:
    Given a home directory with a private key in ".ssh/id_ed25519" and a secret in "projekt/.env"

  Scenario: En bilagekatalog som är en symlänk till hemkatalogen avvisas vid sändning
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When I try to send the file ".ssh/id_ed25519" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: En absolut sökväg in i hemkatalogen avvisas när bilagekatalogen är en symlänk
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When I try to send the absolute path to ".ssh/id_ed25519" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: Ingenting sparas när bilagekatalogen är en symlänk
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When an attachment is saved with the file name "authorized_keys"
    Then the save should be rejected with an error that mentions "symlänk"
    And no new file should exist in the home directory

  Scenario: En bilagekatalog som ligger under en symlänk avvisas
    Given "Downloads" is a symlink to the home directory
    And the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: En bilagekatalog som andra kan skriva i avvisas
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And the attachment directory has mode 777
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "skrivbar"

  Scenario: En bilagekatalog som ägs av någon annan avvisas
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And the attachment directory is owned by another user
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "ägs inte av dig"

  Scenario: En relativ PROTONMAIL_ATTACHMENT_DIR avvisas
    Given PROTONMAIL_ATTACHMENT_DIR is "bilagor"
    When the settings are read in
    Then loading should fail with an error that mentions "absolut"

  Scenario: Bilagekatalogen skapas när servern startar
    Given PROTONMAIL_ATTACHMENT_DIR points to "Downloads/protonmail-mcp", which does not exist
    When the server starts
    Then the attachment directory should exist with mode 700

  Scenario: Servern startar även när bilagekatalogen är en symlänk, men varnar
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When the server starts
    Then the server should have started
    And the log should warn about the attachment directory
    And the symlink "Downloads/protonmail-mcp" should remain

  Scenario: En hård länk till en fil utanför bilagekatalogen skickas inte
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And a hard link "kopia.txt" in the attachment directory to "projekt/anteckning.txt" in the home directory
    When I try to send the file "kopia.txt" as an attachment
    Then the send should be rejected with an error that mentions "hårda länkar"

  Scenario Outline: Filer som ser ut att innehålla hemligheter skickas inte
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "<fil>"
    When I try to send the file "<fil>" as an attachment
    Then the send should be rejected with an error that mentions "hemligheter"

    Examples:
      | fil                    |
      | .env                   |
      | projekt/.env           |
      | .env.local             |
      | .ssh/config            |
      | .gnupg/pubring.kbx     |
      | id_ed25519             |
      | id_rsa.pub             |
      | server.pem             |
      | privat.key             |
      | .netrc                 |
      | .aws/credentials       |
      | login.keychain-db      |
      | Keychains/login.db     |

  Scenario: En privat nyckel med ett oskyldigt filnamn skickas inte
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "faktura.txt"
    And "faktura.txt" in the attachment directory contains a private OpenSSH key
    When I try to send the file "faktura.txt" as an attachment
    Then the send should be rejected with an error that mentions "hemligheter"

  Scenario Outline: Vanliga filer med liknande namn går att skicka
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "<fil>"
    When I try to send the file "<fil>" as an attachment
    Then an attachment with the name "<namn>" should have been built

    Examples:
      | fil                  | namn                 |
      | id_kort.pdf          | id_kort.pdf          |
      | environment.txt      | environment.txt      |
      | nyckeltal.xlsx       | nyckeltal.xlsx       |
      | rapport/offert.pdf   | offert.pdf           |
