Feature: Search finds words with åäö and words in encoded headers
  As a Swedish user
  I want to be able to search for subjects and senders with å, ä and ö
  so that the search does not silently answer "no hits" for emails that exist.

  Background note: Bridge compares SUBJECT and FROM with the undecoded header values.

  Scenario: A word with ä in a Q-encoded subject is found
    Given INBOX has the email with UID "11041" and the subject "=?utf-8?q?Svenska_Fj=C3=A4llklubben_oktober_2027?="
    And INBOX has the email with UID "11042" and the subject "Något annat"
    When I search for the subject "fjällklubben"
    Then the hits should be UID "11041"
    And the search should be complete

  Scenario: An ASCII word inside a B-encoded subject is found
    Given INBOX has the email with UID "7" and the subject "=?UTF-8?B?RmFrdHVyYSBmcsOlbiDDhWhsw6lucw==?="
    When I search for the subject "Faktura"
    Then the hits should be UID "7"

  Scenario: A sender name with Å is found
    Given INBOX has the email with UID "8" from "=?utf-8?q?=C3=85sa_Str=C3=B6m?= <asa@example.se>"
    When I search for the sender "Åsa Ström"
    Then the hits should be UID "8"

  Scenario: The response says so when not all emails could be checked
    Given INBOX has 15 ordinary emails
    And at most 10 emails are checked locally
    When I search for the subject "ä"
    Then the search should not be complete
    And the response should explain that since or before can narrow the search

  Scenario: Older unencoded hits on an ASCII word are still found
    Given INBOX has the email with UID "500" and the subject "Kvitto 2019"
    And INBOX has 15 ordinary emails
    And at most 10 emails are checked locally
    When I search for the subject "kvitto"
    Then the hits should be UID "500"
