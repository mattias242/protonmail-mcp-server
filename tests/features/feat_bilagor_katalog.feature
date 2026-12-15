Feature: The attachment directory protects the file system
  As a user who lets an AI client save and send attachments
  I want all file access to stay in an attachment directory of its own
  so that an email or a wrong path cannot read or write other files.

  Scenario: The directory is created when needed with permissions for the owner only
    Given an attachment directory that does not exist yet
    When an attachment is saved with the file name "faktura.pdf"
    Then the attachment directory should exist with mode 700
    And the file "faktura.pdf" should exist in the attachment directory

  Scenario: The sender's file name with a path is sanitised to a clean file name
    Given an empty attachment directory
    When an attachment is saved with the file name "../../.ssh/authorized_keys"
    Then the file "authorized_keys" should exist in the attachment directory
    And nothing should have been written outside the attachment directory

  Scenario: The sender's file name with a Windows path is sanitised
    Given an empty attachment directory
    When an attachment is saved with the file name "..\\..\\Windows\\evil.bat"
    Then the file "evil.bat" should exist in the attachment directory

  Scenario: Control characters and direction marks are removed from the sender's file name
    Given an empty attachment directory
    When an attachment is saved with the file name "rapport‮fdp.exe\n"
    Then the file "rapportfdp.exe" should exist in the attachment directory

  Scenario: A file name that is only dots becomes a neutral name
    Given an empty attachment directory
    When an attachment of the type "application/pdf" is saved with the file name ".."
    Then the file "bilaga.pdf" should exist in the attachment directory

  Scenario: A name clash gives a suffix and never overwrites an existing file
    Given an attachment directory that already contains "faktura.pdf" with the content "gammal"
    When an attachment is saved with the file name "faktura.pdf"
    Then the file "faktura (1).pdf" should exist in the attachment directory
    And "faktura.pdf" should still have the content "gammal"

  Scenario: A symlink with the attachment's name is not followed when saving
    Given an empty attachment directory
    And a symlink "faktura.pdf" in the attachment directory that points to a file outside
    When an attachment is saved with the file name "faktura.pdf"
    Then the file "faktura (1).pdf" should exist in the attachment directory
    And the file outside should be untouched

  Scenario: A file in the attachment directory can be chosen to be sent
    Given an empty attachment directory
    And the file "offert.pdf" in the attachment directory
    When I choose the file "offert.pdf" to send
    Then the chosen file should be "offert.pdf" in the attachment directory

  Scenario: An absolute path within the attachment directory is accepted
    Given an empty attachment directory
    And the file "offert.pdf" in the attachment directory
    When I choose the absolute path to "offert.pdf" to send
    Then the chosen file should be "offert.pdf" in the attachment directory

  Scenario: Path traversal out of the attachment directory is rejected
    Given an empty attachment directory
    And a file "hemlig.txt" outside the attachment directory
    When I choose the file "../hemlig.txt" to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: An absolute path outside the attachment directory is rejected
    Given an empty attachment directory
    And a file "hemlig.txt" outside the attachment directory
    When I choose the absolute path to the file outside to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: A symlink pointing out of the attachment directory is rejected
    Given an empty attachment directory
    And a symlink "genvag.txt" in the attachment directory that points to a file outside
    When I choose the file "genvag.txt" to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: A file name with control characters is rejected
    Given an empty attachment directory
    When I choose the file "offert\n.pdf" to send
    Then the choice should be rejected with an error that mentions "kontrolltecken"

  Scenario: A file that does not exist gives an understandable error
    Given an empty attachment directory
    When I choose the file "saknas.pdf" to send
    Then the choice should be rejected with an error that mentions "finns inte"

  Scenario: A directory cannot be sent as an attachment
    Given an empty attachment directory
    And the subdirectory "mapp" in the attachment directory
    When I choose the file "mapp" to send
    Then the choice should be rejected with an error that mentions "inte en vanlig fil"

  Scenario: The attachment directory can be set with PROTONMAIL_ATTACHMENT_DIR
    Given PROTONMAIL_ATTACHMENT_DIR points to a directory of its own
    When the settings are read
    Then the attachment directory should be that directory

  Scenario: Without a setting ~/Downloads/protonmail-mcp is used
    Given PROTONMAIL_ATTACHMENT_DIR is not set
    When the settings are read
    Then the attachment directory should be "~/Downloads/protonmail-mcp" in the home directory
