# Tool Specification: UART GUI

This page defines the technical contract for the UART/debug GUI.

This is a technical-specification page: it turns the paired PRD into flags, inputs, outputs, errors, artifacts, and validation expectations.



## Contract

The GUI should be layered on shared UART/debug backend behavior. It may provide
interactive controls, logs, and status views, but protocol handling, command
validation, and error text should stay aligned with the CLI contract.

## Expected Views

| View | Contract |
| --- | --- |
| Connection | Port/config selection, connect/disconnect state, and last error. |
| Commands | Buttons or forms for supported debug actions. |
| Logs | Timestamped command, response, timeout, and protocol messages. |
| State | Readable board/target status when the backend exposes it. |
