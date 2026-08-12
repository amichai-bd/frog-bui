# Tool PRD: UART GUI

This page defines user-facing requirements for the UART/debug GUI.

This is a product-requirements page: it explains user goals and acceptance intent before the technical spec turns those goals into interfaces and commands.



## Goals

- Present connection state, command status, logs, and common debug actions.
- Reuse CLI/backend concepts rather than inventing a second protocol path.
- Make failures visible and understandable to a human operator.

## Non-Goals

- Owning core debug behavior that cannot run from the CLI.
- Saving generated board or protocol artifacts as source.
