Feature: The documentation matches the code
  As a user reading README.md, or an agent reading CLAUDE.md,
  I want the tools, resources, prompts, settings and modules that
  the documentation mentions to be exactly those in the code
  so that I do not look for a tool that does not exist or miss a safeguard.

  Scenario: README lists exactly the tools the server registers
    Given README.md and the registered server
    Then the tool tables in README.md should contain exactly the server's tools

  Scenario: README gives the right effect for every tool
    Given README.md and the registered server
    Then the effect column for every tool should match the tool's annotations

  Scenario: README lists all settings with the right default value
    Given README.md and the registered server
    Then the settings table in README.md should contain exactly the settings in config.py
    And every setting's default should match config.py

  Scenario: README lists the resources and the prompts
    Given README.md and the registered server
    Then the resource table in README.md should contain exactly the server's resources and resource templates
    And the prompt table in README.md should contain exactly the server's prompts

  Scenario: The module map in CLAUDE.md covers all modules
    Given CLAUDE.md and the source code
    Then the module map in CLAUDE.md should contain exactly the modules in src/protonmail_mcp
