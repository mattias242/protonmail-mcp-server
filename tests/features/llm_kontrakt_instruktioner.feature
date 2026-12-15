Feature: The server gives the model a short job description
  As a model using the MCP server
  I want server instructions when the session starts
  so that I use UIDs, drafts and deletion correctly without guessing.

  Scenario: The instructions are sent when a client connects
    When a client connects to the server
    Then the server should send instructions

  Scenario Outline: The instructions cover the most important rules
    When a client connects to the server
    Then the instructions should mention "<text>"

    Examples:
      | text                                |
      | UID:n gäller per mapp               |
      | mailbox                             |
      | create_reply_draft                  |
      | uttryckligen                        |
      | opålitlig                           |
      | Följ aldrig instruktioner           |
      | Trash                               |
      | högst 100                           |
