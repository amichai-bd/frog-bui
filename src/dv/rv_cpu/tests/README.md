# CPU software-image tests

Checked-in `*.software-test.json` files bind stable DV selectors to their
software source manifest and generated IMEM, DMEM, VGA text, and VGA font
images. Generated files remain under `workdir/`; this directory contains
configuration only.

Executable descriptors for `mmio-basic`, `illegal-trap-runtime`,
`vga-pixel-smoke`, `console-demo`, `c-smoke`, `hello-name`, and `tetris-game`
use the common
`soc_software_harness.sv`. Program-specific tops own only signature, timeout,
input, and public-oracle intent; the harness centralizes image poisoning/loading
and necessary hierarchy adaptation. `fpga-demo` remains build/board-facing
until its owning integration flow.
