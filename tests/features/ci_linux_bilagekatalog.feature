Feature: Bilagekatalogen är lika svår att kapa på Linux som på macOS
  Som användare som kör servern på Linux (eller i CI)
  vill jag att samma skydd gäller som på macOS
  så att en fil inte kan bytas ut och en symlänk inte kan smita igenom bara för att filsystemet eller användaren är en annan.

  Background:
    Given an attachment directory with the file "offert.pdf"

  Scenario: En fil som byts mot en ny fil med samma inodnummer skickas inte
    Given "offert.pdf" is swapped after the check for a new file that reuses the inode number
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "ändrades"

  Scenario: Som root räknas ingen symlänk som systemets egen
    Given the server runs as root
    And the attachment directory is reached via the symlink "via" owned by root
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: En root-ägd symlänk i en katalog som andra kan skriva i avvisas
    Given the attachment directory is reached via the symlink "delad/via" owned by root
    And the directory "delad" has mode 777
    When I try to send "offert.pdf" as an attachment
    Then the send should be rejected with an error that mentions "symlänk"

  Scenario: Systemets egna symlänkar, som /var på macOS, fungerar fortfarande
    Given the server does not run as root
    And the attachment directory is reached via the symlink "system/via" owned by root
    When I try to send "offert.pdf" as an attachment
    Then an attachment with the name "offert.pdf" should have been built
