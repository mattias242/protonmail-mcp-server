Feature: Skicka bilagor från bilagekatalogen
  Som MCP-klient som skickar, svarar på eller vidarebefordrar mejl
  vill jag kunna bifoga filer från bilagekatalogen
  så att mottagaren får filerna med rätt namn och typ — utan att andra filer kan läcka.

  Background:
    Given my account is "me@proton.me" and the attachment directory contains "offert.pdf"

  Scenario: Ett mejl med en bilaga blir multipart/mixed med texten först
    When I send a message to "bob@example.se" with the attachment "offert.pdf"
    Then the email should be "multipart/mixed"
    And the first part should be the text
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: Ett mejl med HTML och bilaga har text och HTML före bilagan
    When I send an email with HTML to "bob@example.se" with the attachment "offert.pdf"
    Then the email should be "multipart/mixed"
    And the first part should be "multipart/alternative" with text and HTML
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: Ett filnamn med svenska tecken kodas enligt RFC 2231
    Given the attachment directory also contains "Offert åäö.pdf"
    When I send a message to "bob@example.se" with the attachment "Offert åäö.pdf"
    Then the attachment's Content-Disposition should contain "filename*=utf-8''Offert%20%C3%A5%C3%A4%C3%B6.pdf"
    And the email should have the attachment "Offert åäö.pdf" of the type "application/pdf" with the file's content

  Scenario: En fil med okänd filändelse skickas som application/octet-stream
    Given the attachment directory also contains "data.okand"
    When I send a message to "bob@example.se" with the attachment "data.okand"
    Then the email should have the attachment "data.okand" of the type "application/octet-stream" with the file's content

  Scenario: En fil utanför bilagekatalogen skickas inte
    Given a file "hemlig.txt" outside the attachment directory
    When I send a message to "bob@example.se" with the attachment "../utanfor/hemlig.txt"
    Then the send should be rejected with an error that mentions "bilagekatalogen"
    And no email should have been sent

  Scenario: Fler än 20 bilagor avvisas
    When I send a message to "bob@example.se" with the attachment "offert.pdf" 21 times
    Then the send should be rejected with an error that mentions "högst 20"
    And no email should have been sent

  Scenario: Bilagor över 25 MB tillsammans avvisas
    Given the attachment directory also contains "stor1.bin" and "stor2.bin" of 13 MB each
    When I send a message to "bob@example.se" with the attachments "stor1.bin" and "stor2.bin"
    Then the send should be rejected with an error that mentions "25 MB"
    And no email should have been sent

  Scenario: Ett svar kan ha en bilaga
    Given an email with UID "5" in "INBOX" from "anna@example.se"
    When I reply to the email "5" in "INBOX" with the attachment "offert.pdf"
    Then the reply should go to "anna@example.se" with In-Reply-To set
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content

  Scenario: Ett svar med en fil utanför bilagekatalogen skickas inte
    Given an email with UID "5" in "INBOX" from "anna@example.se"
    And a file "hemlig.txt" outside the attachment directory
    When I reply to the email "5" in "INBOX" with the attachment "../utanfor/hemlig.txt"
    Then the send should be rejected with an error that mentions "bilagekatalogen"
    And no email should have been sent

  Scenario: En vidarebefordran behåller originalets bilagor och får den nya
    Given an email with UID "6" in "INBOX" from "anna@example.se" with the attachment "faktura.pdf"
    When I forward the email "6" in "INBOX" to "bob@example.se" with the attachment "offert.pdf"
    Then the email should have the attachment "faktura.pdf" of the type "application/pdf"
    And the email should have the attachment "offert.pdf" of the type "application/pdf" with the file's content
