Feature: MCP-kontraktet är detsamma efter byte av MCP-SDK
  Som den som byter MCP-SDK (mcp 1.x → 2.x)
  vill jag att allt en klient ser av servern jämförs mot en sparad facitfil
  eftersom ett SDK-byte kan ändra scheman, fel och förmågor utan att något test om
  enskilda verktyg märker det — och modellen bygger sina anrop på just det den ser.

  Scenario: Det klienten ser vid anslutning är oförändrat
    When an MCP client connects and lists tools, resources, resource templates and prompts
    Then serverInfo, the instructions and the capabilities should be as in the snapshot file
    And the tools' names, titles, schemas and annotations should be as in the snapshot file
    And the resources, resource templates and prompts should be as in the snapshot file

  Scenario: Felen modellen ser är oförändrade
    When an MCP client makes calls that give errors
    Then the errors should be as in the snapshot file
    And the server's own error messages should reach the client in full
    And no resource error should have an English prefix from the SDK

  Scenario: Ett verktyg som policyn vägrar ger den svenska vägran
    Given the server is read-only
    When an MCP client calls "send_email"
    Then the call should give an error that mentions "skrivskydd"
    And the error should not start with "Error executing tool"

  Scenario: Verktygsbeskrivningarna är desamma på alla Python-versioner
    When an MCP client connects and lists tools, resources, resource templates and prompts
    Then no tool description should have the docstring's indentation or trailing blank lines
