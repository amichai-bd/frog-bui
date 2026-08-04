# bin

Ownership: Repo-local wrapper scripts and host-tool entrypoints.

- `frog-build` / `frog-build.cmd` - repo-local Python builder wrapper. It
  invokes `tools/build/frog_builder.py` and currently implements hosted-safe
  bootstrap, host-check, config-QA, and target-list actions. Contract:
  `wiki/devops/python-builder.md`.
- `frog-uart-ctrl` / `frog-uart-ctrl.cmd` - UART/debug protocol CLI. It invokes
  `tools/uart_ctrl/uart_ctrl.py`; `--dry-run` is hardware-free, while live use
  requires `pyserial` from `tools/uart_ctrl/requirements.txt`. Contract:
  `wiki/tools/uart-cli/PRD.md` and `wiki/tools/uart-cli/specs.md`.

Further wrappers are filled by later workshop issues. See
`wiki/project/root-layout.md`.
