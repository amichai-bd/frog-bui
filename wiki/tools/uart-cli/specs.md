# Tool Specification: uart-cli

Purpose: define the technical contract for the UART/debug CLI.

## Contract

The CLI should follow `wiki/tools/BKM-tools.md`: help output, stable exit codes,
clear errors, optional JSON output for agents, and dry-run behavior where a
command would otherwise touch hardware.

## Expected Command Areas

| Area | Contract |
| --- | --- |
| Connection | Select port, baud/config, timeout, and target mode explicitly. |
| Debug actions | Expose supported reset, halt/resume, memory, register, or packet commands as they mature. |
| Output | Provide concise human text and JSON when useful for automation. |
| Failures | Report unsupported selector, timeout, frame/protocol error, or unavailable port before retrying blindly. |
