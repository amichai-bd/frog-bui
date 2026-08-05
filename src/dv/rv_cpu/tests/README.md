# CPU software-image tests

Checked-in `*.software-test.json` files bind stable DV selectors to their
software source manifest and generated IMEM, DMEM, VGA text, and VGA font
images. Generated files remain under `workdir/`; this directory contains
configuration only.

Issue #26 adds descriptors for `mmio-basic`, `vga-pixel-smoke`,
`console-demo`, and `fpga-demo`. The first three have simulation-first contract
descriptors; `fpga-demo` remains build/board-facing until later integration.
