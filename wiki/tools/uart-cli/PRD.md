# Tool PRD: uart-cli

Purpose: define user-facing requirements for the UART/debug command-line tool.

The CLI is the scriptable control surface for UART/debug flows. It should let a
human or agent connect to the board or simulation endpoint, issue supported
debug commands, and receive deterministic text or JSON output.

## Goals

- Provide repeatable command-line access to UART/debug actions.
- Keep errors actionable: name the port, command, timeout, or protocol failure.
- Support dry-run or no-hardware checks where practical.
- Avoid GUI-only behavior; automation must work through the CLI.
