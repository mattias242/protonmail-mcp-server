Feature: Keynote presentations (.key) can be attached
  As a user who sends presentations from my Mac
  I want to be able to attach Keynote files, which also end in .key,
  without the block on private keys kicking in needlessly
  — but a real private key is still to be stopped.

  Scenario: A Keynote presentation is attached
    Given the attachment directory has a Keynote presentation "Kvartal.key"
    When the file "Kvartal.key" is turned into an attachment
    Then the attachment "Kvartal.key" should be created

  Scenario: A private key with the extension .key is stopped
    Given the attachment directory has a private key "server.key"
    When the file "server.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"

  Scenario: A .key file that is not a Keynote presentation is stopped
    Given the attachment directory has the text file "okand.key" with the content "abc123"
    When the file "okand.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"

  Scenario: A zip file with the extension .key that contains a private key is stopped
    Given the attachment directory has a Keynote-like file "lurig.key" that contains a private key
    When the file "lurig.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "privat nyckel"

  Scenario: Other secret names are stopped even if the file looks like a Keynote presentation
    Given the attachment directory has a Keynote presentation "id_rsa.key"
    When the file "id_rsa.key" is turned into an attachment
    Then the attachment should be refused with an error that mentions "hemligheter"
