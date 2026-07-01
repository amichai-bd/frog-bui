# Tool PRD: uart-cli

## TLDR

This page is about Tool PRD: uart-cli. This page define user-facing requirements for the UART/debug command-line tool.

This is a product-requirements page: it explains user goals and acceptance intent before the technical spec turns those goals into interfaces and commands.


Purpose: define user-facing requirements for the UART/debug command-line tool.

The CLI is the scriptable control surface for UART/debug flows. It should let a
human or agent connect to the board or simulation endpoint, issue supported
debug commands, and receive deterministic text or JSON output.

## Goals

- Provide repeatable command-line access to UART/debug actions.
- Keep errors actionable: name the port, command, timeout, or protocol failure.
- Support dry-run or no-hardware checks where practical.
- Avoid GUI-only behavior; automation must work through the CLI.
