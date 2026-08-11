# bin

Ownership: Repo-local wrapper scripts and host-tool entrypoints.

- `frog-build` / `frog-build.cmd` - thin repo-local Python builder wrappers.
  They invoke `tools/build/frog_builder.py` for direct actions and friendly
  `-ip` simulation/regression/lint/FPGA/stats mappings. Contracts:
  `wiki/devops/python-builder.md` and `wiki/tools/frog-build/specs.md`.
- `frog-uart-ctrl` / `frog-uart-ctrl.cmd` - UART/debug protocol CLI. It invokes
  `tools/uart_ctrl/uart_ctrl.py`; `--dry-run` is hardware-free, while live use
  requires `pyserial` from `tools/uart_ctrl/requirements.txt`. Contract:
  `wiki/tools/uart-cli/PRD.md` and `wiki/tools/uart-cli/specs.md`.

Further wrappers are filled by later workshop issues. See
`wiki/project/root-layout.md`.
