Feature: Fetch an attachment from an email
  As an MCP client that sees an attachment in get_email
  I want to be able to save it in the attachment directory or read it directly
  so that I can keep working with the file without opening Proton.

  Background:
    Given an email with UID "42" in "INBOX" with a body and the attachments "faktura.pdf" and "anteckning.txt"

  Scenario: The attachment is saved in the attachment directory
    When I fetch attachment 0 from the email "42" in "INBOX"
    Then the file "faktura.pdf" should exist in the attachment directory with the attachment's content
    And the response should give the path, the size, the type "application/pdf" and sha256

  Scenario: Fetching the same attachment twice does not overwrite the first file
    When I fetch attachment 0 from the email "42" in "INBOX"
    And I fetch attachment 0 from the email "42" in "INBOX"
    Then the file "faktura (1).pdf" should exist in the attachment directory with the attachment's content
    And the file "faktura.pdf" should exist in the attachment directory with the attachment's content

  Scenario: A small binary attachment can be read directly as base64
    When I fetch attachment 0 from the email "42" in "INBOX" without saving
    Then the response should contain the attachment base64-encoded
    And nothing should have been saved in the attachment directory

  Scenario: A text attachment is read directly as text
    When I fetch attachment 1 from the email "42" in "INBOX" without saving
    Then the response should contain the text "Räksmörgås på fredag"

  Scenario: An attachment over the limit cannot be read directly
    Given the limit for direct reading is 4 bytes
    When I fetch attachment 0 from the email "42" in "INBOX" without saving
    Then the fetch should be rejected with an error that mentions "save=True"

  Scenario: A sender-controlled file name with a path cannot write outside the directory
    Given an email with UID "7" in "INBOX" with an attachment called "../../../.zshrc"
    When I fetch attachment 0 from the email "7" in "INBOX"
    Then the file "zshrc" should exist in the attachment directory with the attachment's content
    And nothing should have been written outside the attachment directory

  Scenario: An index outside the list gives an understandable error
    When I fetch attachment 5 from the email "42" in "INBOX"
    Then the fetch should be rejected with an error that mentions "2 bilagor"

  Scenario: A UID that does not exist in the mailbox gives an understandable error
    When I fetch attachment 0 from the email "99" in "INBOX"
    Then the fetch should be rejected with an error that mentions "Inget meddelande med UID 99"
