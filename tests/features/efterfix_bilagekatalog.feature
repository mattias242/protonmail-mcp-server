Feature: The attachment directory cannot be hijacked
  As a user who lets an AI client send files from the attachment directory
  I want the directory not to be replaceable by a symlink or shared with others
  so that an unpacked zip or a prompt injection cannot get my keys sent.

  Background:
    Given a home directory with a private key in ".ssh/id_ed25519" and a secret in "projekt/.env"

  Scenario: An attachment directory that is a symlink to the home directory is rejected when sending
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When I try to send the file ".ssh/id_ed25519" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: An absolute path into the home directory is rejected when the attachment directory is a symlink
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When I try to send the absolute path to ".ssh/id_ed25519" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: Nothing is saved when the attachment directory is a symlink
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When an attachment is saved with the file name "authorized_keys"
    Then the save should be rejected with an error that mentions "symlänk"
    And no new file should exist in the home directory

  Scenario: An attachment directory below a symlink is rejected
    Given "Downloads" is a symlink to the home directory
    And the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: An attachment directory that others can write to is rejected
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And the attachment directory has mode 777
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "skrivbar"

  Scenario: An attachment directory owned by someone else is rejected
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And the attachment directory is owned by another user
    When I try to send the file "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "ägs inte av dig"

  Scenario: A relative PROTONMAIL_ATTACHMENT_DIR is rejected
    Given PROTONMAIL_ATTACHMENT_DIR is "bilagor"
    When the settings are read in
    Then loading should fail with an error that mentions "absolut"

  Scenario: The attachment directory is created when the server starts
    Given PROTONMAIL_ATTACHMENT_DIR points to "Downloads/protonmail-mcp", which does not exist
    When the server starts
    Then the attachment directory should exist with mode 700

  Scenario: The server starts even when the attachment directory is a symlink, but warns
    Given the attachment directory is the symlink "Downloads/protonmail-mcp" pointing to ".."
    When the server starts
    Then the server should have started
    And the log should warn about the attachment directory
    And the symlink "Downloads/protonmail-mcp" should remain

  Scenario: A hard link to a file outside the attachment directory is not sent
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "offert.pdf"
    And a hard link "kopia.txt" in the attachment directory to "projekt/anteckning.txt" in the home directory
    When I try to send the file "kopia.txt" as an attachment
    Then the send should be rejected with an error that mentions "hårda länkar"

  Scenario Outline: Files that look like they contain secrets are not sent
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

  Scenario: A private key with an innocent file name is not sent
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "faktura.txt"
    And "faktura.txt" in the attachment directory contains a private OpenSSH key
    When I try to send the file "faktura.txt" as an attachment
    Then the send should be rejected with an error that mentions "hemligheter"

  Scenario Outline: Ordinary files with similar names can be sent
    Given the attachment directory is "Downloads/protonmail-mcp" with the file "<fil>"
    When I try to send the file "<fil>" as an attachment
    Then an attachment with the name "<namn>" should have been built

    Examples:
      | fil                  | namn                 |
      | id_kort.pdf          | id_kort.pdf          |
      | environment.txt      | environment.txt      |
      | nyckeltal.xlsx       | nyckeltal.xlsx       |
      | rapport/offert.pdf   | offert.pdf           |
