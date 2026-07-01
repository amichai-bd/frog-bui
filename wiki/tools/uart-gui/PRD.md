# Tool PRD: uart-gui

## TLDR

This page is about Tool PRD: uart-gui. This page define user-facing requirements for the UART/debug GUI.

This is a product-requirements page: it explains user goals and acceptance intent before the technical spec turns those goals into interfaces and commands.


Purpose: define user-facing requirements for the UART/debug GUI.

The GUI is a human convenience layer over the same UART/debug concepts exposed
by the CLI. It should help inspect board state and run common actions without
creating a hidden workflow that agents cannot reproduce.

## Goals

- Present connection state, command status, logs, and common debug actions.
- Reuse CLI/backend concepts rather than inventing a second protocol path.
- Make failures visible and understandable to a human operator.

## Non-Goals

- Owning core debug behavior that cannot run from the CLI.
- Saving generated board or protocol artifacts as source.
