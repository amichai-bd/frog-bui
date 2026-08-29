# bin

Ownership: Repo-local wrapper scripts and host-tool entrypoints.

- `frog-build` / `frog-build.cmd` - thin repo-local Python builder wrappers.
  They invoke `tools/build/frog_builder.py` for direct actions and friendly
  `-ip` simulation/regression/lint/FPGA/stats mappings. Contracts:
  `wiki/devops/python-builder.md` and `wiki/tools/frog-build/specs.md`.
- `frog-uart-ctrl` / `frog-uart-ctrl.cmd` - UART host/control protocol CLI. It invokes
  `tools/uart_ctrl/uart_ctrl.py`; `--dry-run` is hardware-free, while live use
  requires `pyserial` from `tools/uart_ctrl/requirements.txt`. Contract:
  `wiki/tools/uart-cli/PRD.md` and `wiki/tools/uart-cli/specs.md`.
- `frog-uart-gui` / `frog-uart-gui.cmd` - local FROG FPGA Control Center. It
  invokes `tools/uart_ctrl/uart_gui.py` and reuses the UART CLI/controller and
  builder-owned FPGA flows. Contract: `wiki/tools/uart-gui/PRD.md` and
  `wiki/tools/uart-gui/specs.md`.

Further wrappers are filled by later workshop issues. See
`wiki/project/root-layout.md`.
