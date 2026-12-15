Feature: The attachment directory is as hard to hijack on Linux as on macOS
  As a user who runs the server on Linux (or in CI)
  I want the same protection as on macOS
  so that a file cannot be swapped and a symlink cannot slip through just because the file system or the user is different.

  Background:
    Given an attachment directory with the file "offert.pdf"

  Scenario: A file replaced by a new file with the same inode number is not sent
    Given "offert.pdf" is swapped after the check for a new file that reuses the inode number
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "ändrades"

  Scenario: As root, no symlink counts as the system's own
    Given the server runs as root
    And the attachment directory is reached via the symlink "via" owned by root
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: A root-owned symlink in a directory that others can write to is rejected
    Given the attachment directory is reached via the symlink "delad/via" owned by root
    And the directory "delad" has mode 777
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: The system's own symlinks, such as /var on macOS, still work
    Given the server does not run as root
    And the attachment directory is reached via the symlink "system/via" owned by root
    When I try to send "offert.pdf" as an attachment
    Then an attachment with the name "offert.pdf" should have been built
