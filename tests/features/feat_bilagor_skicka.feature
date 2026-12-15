Feature: Send attachments from the attachment directory
  As an MCP client that sends, replies to or forwards email
  I want to be able to attach files from the attachment directory
  so that the recipient gets the files with the right name and type — without other files leaking.

  Background:
    Given my account is "me@proton.me" and the attachment directory contains "offert.pdf"

  Scenario: An email with an attachment becomes multipart/mixed with the text first
    When I send a message to "bob@example.se" with the attachment "offert.pdf"
    Then the email should be "multipart/mixed"
    And the first part should be the text
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: An email with HTML and an attachment has text and HTML before the attachment
    When I send an email with HTML to "bob@example.se" with the attachment "offert.pdf"
    Then the email should be "multipart/mixed"
    And the first part should be "multipart/alternative" with text and HTML
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: A file name with Swedish characters is encoded according to RFC 2231
    Given the attachment directory also contains "Offert åäö.pdf"
    When I send a message to "bob@example.se" with the attachment "Offert åäö.pdf"
    Then the attachment's Content-Disposition should contain "filename*=utf-8''Offert%20%C3%A5%C3%A4%C3%B6.pdf"
    And the email should have the attachment "Offert åäö.pdf" of the type "application/pdf" with the file's content

  Scenario: A file with an unknown extension is sent as application/octet-stream
    Given the attachment directory also contains "data.okand"
    When I send a message to "bob@example.se" with the attachment "data.okand"
    Then the email should have the attachment "data.okand" of the type "application/octet-stream" with the file's content

  Scenario: A file outside the attachment directory is not sent
    Given a file "hemlig.txt" outside the attachment directory
    When I send a message to "bob@example.se" with the attachment "../utanfor/hemlig.txt"
    Then the send should be rejected with an error that mentions "bilagekatalogen"
    And no email should have been sent

  Scenario: More than 20 attachments are rejected
    When I send a message to "bob@example.se" with the attachment "offert.pdf" 21 times
    Then the send should be rejected with an error that mentions "högst 20"
    And no email should have been sent

  Scenario: Attachments over 25 MB together are rejected
    Given the attachment directory also contains "stor1.bin" and "stor2.bin" of 13 MB each
    When I send a message to "bob@example.se" with the attachments "stor1.bin" and "stor2.bin"
    Then the send should be rejected with an error that mentions "25 MB"
    And no email should have been sent

  Scenario: A reply can have an attachment
    Given an email with UID "5" in "INBOX" from "anna@example.se"
    When I reply to the email "5" in "INBOX" with the attachment "offert.pdf"
    Then the reply should go to "anna@example.se" with In-Reply-To set
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: A reply with a file outside the attachment directory is not sent
    Given an email with UID "5" in "INBOX" from "anna@example.se"
    And a file "hemlig.txt" outside the attachment directory
    When I reply to the email "5" in "INBOX" with the attachment "../utanfor/hemlig.txt"
    Then the send should be rejected with an error that mentions "bilagekatalogen"
    And no email should have been sent

  Scenario: A forward keeps the original's attachments and gets the new one
    Given an email with UID "6" in "INBOX" from "anna@example.se" with the attachment "faktura.pdf"
    When I forward the email "6" in "INBOX" to "bob@example.se" with the attachment "offert.pdf"
    Then the email should have the attachment "faktura.pdf" of the type "application/pdf"
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content
