Feature: The MCP contract is the same after a change of MCP SDK
  As the one who changes the MCP SDK (mcp 1.x → 2.x)
  I want everything a client sees of the server to be compared with a saved reference file
  since an SDK change can change schemas, errors and capabilities without any test of
  single tools noticing it — and the model builds its calls on exactly what it sees.

  Scenario: What the client sees on connecting is unchanged
    When an MCP client connects and lists tools, resources, resource templates and prompts
    Then serverInfo, the instructions and the capabilities should be as in the snapshot file
    And the tools' names, titles, schemas and annotations should be as in the snapshot file
    And the resources, resource templates and prompts should be as in the snapshot file

  Scenario: The errors the model sees are unchanged
    When an MCP client makes calls that give errors
    Then the errors should be as in the snapshot file
    And the server's own error messages should reach the client in full
    And no resource error should have an English prefix from the SDK

  Scenario: A tool the policy refuses gives the Swedish refusal
    Given the server is read-only
    When an MCP client calls "send_email"
    Then the call should give an error that mentions "skrivskydd"
    And the error should not start with "Error executing tool"

  Scenario: The tool descriptions are the same on all Python versions
    When an MCP client connects and lists tools, resources, resource templates and prompts
    Then no tool description should have the docstring's indentation or trailing blank lines
