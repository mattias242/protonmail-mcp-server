Feature: Bilagekatalogen skyddar filsystemet
  Som användare som låter en AI-klient spara och skicka bilagor
  vill jag att all filåtkomst stannar i en egen bilagekatalog
  så att ett mejl eller en felaktig sökväg inte kan läsa eller skriva andra filer.

  Scenario: Katalogen skapas vid behov med rättigheter bara för ägaren
    Given an attachment directory that does not exist yet
    When an attachment is saved with the file name "faktura.pdf"
    Then the attachment directory should exist with mode 700
    And the file "faktura.pdf" should exist in the attachment directory

  Scenario: Avsändarens filnamn med sökväg saneras till ett rent filnamn
    Given an empty attachment directory
    When an attachment is saved with the file name "../../.ssh/authorized_keys"
    Then the file "authorized_keys" should exist in the attachment directory
    And nothing should have been written outside the attachment directory

  Scenario: Avsändarens filnamn med Windows-sökväg saneras
    Given an empty attachment directory
    When an attachment is saved with the file name "..\\..\\Windows\\evil.bat"
    Then the file "evil.bat" should exist in the attachment directory

  Scenario: Kontrolltecken och riktningsmarkörer tas bort ur avsändarens filnamn
    Given an empty attachment directory
    When an attachment is saved with the file name "rapport‮fdp.exe\n"
    Then the file "rapportfdp.exe" should exist in the attachment directory

  Scenario: Ett filnamn som bara är punkter blir ett neutralt namn
    Given an empty attachment directory
    When an attachment of the type "application/pdf" is saved with the file name ".."
    Then the file "bilaga.pdf" should exist in the attachment directory

  Scenario: Namnkrock ger ett suffix och skriver aldrig över en befintlig fil
    Given an attachment directory that already contains "faktura.pdf" with the content "gammal"
    When an attachment is saved with the file name "faktura.pdf"
    Then the file "faktura (1).pdf" should exist in the attachment directory
    And "faktura.pdf" should still have the content "gammal"

  Scenario: En symlänk med bilagans namn följs inte vid sparning
    Given an empty attachment directory
    And a symlink "faktura.pdf" in the attachment directory that points to a file outside
    When an attachment is saved with the file name "faktura.pdf"
    Then the file "faktura (1).pdf" should exist in the attachment directory
    And the file outside should be untouched

  Scenario: En fil i bilagekatalogen kan väljas för att skickas
    Given an empty attachment directory
    And the file "offert.pdf" in the attachment directory
    When I choose the file "offert.pdf" to send
    Then the chosen file should be "offert.pdf" in the attachment directory

  Scenario: En absolut sökväg inom bilagekatalogen godtas
    Given an empty attachment directory
    And the file "offert.pdf" in the attachment directory
    When I choose the absolute path to "offert.pdf" to send
    Then the chosen file should be "offert.pdf" in the attachment directory

  Scenario: Path traversal ut ur bilagekatalogen avvisas
    Given an empty attachment directory
    And a file "hemlig.txt" outside the attachment directory
    When I choose the file "../hemlig.txt" to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: En absolut sökväg utanför bilagekatalogen avvisas
    Given an empty attachment directory
    And a file "hemlig.txt" outside the attachment directory
    When I choose the absolute path to the file outside to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: En symlänk som pekar ut ur bilagekatalogen avvisas
    Given an empty attachment directory
    And a symlink "genvag.txt" in the attachment directory that points to a file outside
    When I choose the file "genvag.txt" to send
    Then the choice should be rejected with an error that mentions "bilagekatalogen"

  Scenario: Ett filnamn med kontrolltecken avvisas
    Given an empty attachment directory
    When I choose the file "offert\n.pdf" to send
    Then the choice should be rejected with an error that mentions "kontrolltecken"

  Scenario: En fil som inte finns ger ett begripligt fel
    Given an empty attachment directory
    When I choose the file "saknas.pdf" to send
    Then the choice should be rejected with an error that mentions "finns inte"

  Scenario: En katalog kan inte skickas som bilaga
    Given an empty attachment directory
    And the subdirectory "mapp" in the attachment directory
    When I choose the file "mapp" to send
    Then the choice should be rejected with an error that mentions "inte en vanlig fil"

  Scenario: Bilagekatalogen kan ställas in med PROTONMAIL_ATTACHMENT_DIR
    Given PROTONMAIL_ATTACHMENT_DIR points to a directory of its own
    When the settings are read
    Then the attachment directory should be that directory

  Scenario: Utan inställning används ~/Downloads/protonmail-mcp
    Given PROTONMAIL_ATTACHMENT_DIR is not set
    When the settings are read
    Then the attachment directory should be "~/Downloads/protonmail-mcp" in the home directory
