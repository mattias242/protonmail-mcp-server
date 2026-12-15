Feature: Keynote-presentationer (.key) kan bifogas
  Som användare som skickar presentationer från min Mac
  vill jag kunna bifoga Keynote-filer, som också slutar på .key,
  utan att spärren mot privata nycklar slår till i onödan
  — men en riktig privat nyckel ska fortfarande stoppas.

  Scenario: En Keynote-presentation bifogas
    Given the attachment directory has a Keynote presentation "Kvartal.key"
    When the file "Kvartal.key" is turned into an attachment
    Then the attachment "Kvartal.key" should be created

  Scenario: En privat nyckel med ändelsen .key stoppas
    Given the attachment directory has a private key "server.key"
    When the file "server.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"

  Scenario: En .key-fil som inte är en Keynote-presentation stoppas
    Given the attachment directory has the text file "okand.key" with the content "abc123"
    When the file "okand.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"

  Scenario: En zip-fil med ändelsen .key som innehåller en privat nyckel stoppas
    Given the attachment directory has a Keynote-like file "lurig.key" that contains a private key
    When the file "lurig.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "privat nyckel"

  Scenario: Andra hemliga namn stoppas även om filen ser ut som en Keynote-presentation
    Given the attachment directory has a Keynote presentation "id_rsa.key"
    When the file "id_rsa.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"
