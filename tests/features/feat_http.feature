Feature: Servern kan nås över HTTP med en API-nyckel
  Som användare av Perplexity, som bara kan ansluta till MCP-servrar via en URL,
  vill jag kunna köra servern över HTTP (Streamable HTTP) bakom Cloudflare Tunnel och Cloudflare Access
  eftersom Perplexity inte kan starta ett lokalt program — men brevlådan får aldrig
  bli nåbar utan nyckel, och stdio ska fortsätta vara standard för Claude.

  Scenario: Ett anrop utan API-nyckel nekas
    Given the server runs in HTTP mode with an API key
    When a client calls /mcp without a key
    Then the response should be 401
    And the response should not contain anything from the MCP server

  Scenario: Ett anrop med fel API-nyckel nekas
    Given the server runs in HTTP mode with an API key
    When a client calls /mcp with the wrong key
    Then the response should be 401

  Scenario: Med rätt nyckel som Bearer ser klienten alla verktyg
    Given the server runs in HTTP mode with an API key
    When an MCP client connects over HTTP with the key as "Authorization: Bearer"
    Then the client should see 29 tools

  Scenario: Med rätt nyckel i X-API-Key ser klienten alla verktyg
    Given the server runs in HTTP mode with an API key
    When an MCP client connects over HTTP with the key in "X-API-Key"
    Then the client should see 29 tools

  Scenario: Det publika värdnamnet tillåts, ett okänt nekas
    Given the server runs in HTTP mode with an API key and the host name "protonmail-mcp.example.eu"
    When an MCP client connects over HTTP via "protonmail-mcp.example.eu" with the key as "Authorization: Bearer"
    Then the client should see 29 tools
    When a client calls /mcp via "angripare.example" with the right key
    Then the response should not be 200

  Scenario: HTTP-läget startar inte utan API-nyckel
    Given no API key is set
    When the server is started with "--http"
    Then it should end with an error that mentions "PROTONMAIL_HTTP_TOKEN"
    And no HTTP server should have been started

  Scenario: En för kort API-nyckel vägras
    Given the API key is "kort"
    When the server is started with "--http"
    Then it should end with an error that mentions "minst 32 tecken"

  Scenario: HTTP-läget lyssnar bara på den här datorn som standard
    Given the server runs in HTTP mode with an API key
    When the server is started with "--http"
    Then it should listen on 127.0.0.1

  Scenario: Utan flagga körs stdio som förut
    When the server is started without flags
    Then it should run over stdio
