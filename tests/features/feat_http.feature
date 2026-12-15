Feature: The server can be reached over HTTP with an API key
  As a user of Perplexity, which can only connect to MCP servers via a URL,
  I want to be able to run the server over HTTP (Streamable HTTP) behind Cloudflare Tunnel and Cloudflare Access
  since Perplexity cannot start a local program — but the mailbox must never
  become reachable without a key, and stdio is to remain the default for Claude.

  Scenario: A call without an API key is refused
    Given the server runs in HTTP mode with an API key
    When a client calls /mcp without a key
    Then the response should be 401
    And the response should not contain anything from the MCP server

  Scenario: A call with the wrong API key is refused
    Given the server runs in HTTP mode with an API key
    When a client calls /mcp with the wrong key
    Then the response should be 401

  Scenario: With the right key as Bearer the client sees all tools
    Given the server runs in HTTP mode with an API key
    When an MCP client connects over HTTP with the key as "Authorization: Bearer"
    Then the client should see 29 tools

  Scenario: With the right key in X-API-Key the client sees all tools
    Given the server runs in HTTP mode with an API key
    When an MCP client connects over HTTP with the key in "X-API-Key"
    Then the client should see 29 tools

  Scenario: The public host name is allowed, an unknown one is refused
    Given the server runs in HTTP mode with an API key and the host name "protonmail-mcp.example.eu"
    When an MCP client connects over HTTP via "protonmail-mcp.example.eu" with the key as "Authorization: Bearer"
    Then the client should see 29 tools
    When a client calls /mcp via "angripare.example" with the right key
    Then the response should not be 200

  Scenario: HTTP mode does not start without an API key
    Given no API key is set
    When the server is started with "--http"
    Then it should end with an error that mentions "PROTONMAIL_HTTP_TOKEN"
    And no HTTP server should have been started

  Scenario: An API key that is too short is refused
    Given the API key is "kort"
    When the server is started with "--http"
    Then it should end with an error that mentions "minst 32 tecken"

  Scenario: HTTP mode listens only on this computer by default
    Given the server runs in HTTP mode with an API key
    When the server is started with "--http"
    Then it should listen on 127.0.0.1

  Scenario: Without a flag stdio runs as before
    When the server is started without flags
    Then it should run over stdio
