Feature: Ett avbrott mitt i ett anrop ger ett begripligt fel direkt
  Som användare av MCP-servern
  vill jag få veta direkt när anslutningen till Bridge bryts mitt i ett anrop,
  i stället för att vänta ut hela timeouten och få ett obegripligt fel.

  Scenario: Bridge startas om mellan sökningen och hämtningen
    Given a Bridge that closes the connection after the answer to "SEARCH"
    When I search for unread messages with the timeout 5 seconds
    Then I should get an error saying that the connection broke
    And the error should come within 1 second

  Scenario: Bridge stängs i stället för att svara på en markering
    Given a Bridge that closes the connection instead of answering "UID STORE"
    When I mark email 1 as read with the timeout 5 seconds
    Then I should get an error saying that the connection broke
    And the error should come within 1 second

  Scenario: Nästa anrop ansluter på nytt och fungerar
    Given a Bridge that closes the connection after the answer to "SEARCH"
    When I search for unread messages with the timeout 5 seconds
    And I search for unread messages with the timeout 5 seconds again
    Then the second search should give 3 hits
