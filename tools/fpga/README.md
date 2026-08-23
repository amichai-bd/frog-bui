# fpga

Ownership: FPGA wrapper helpers owned by the Python builder flow. Do not add
standalone Quartus user entrypoints here; synthesis, full compile, MIF reload,
programming, and statistics remain builder-owned actions under `tools/build/`.

Human command selection, copy/paste workflows, flags, and troubleshooting:

- `wiki/src/fpga/README.md` — **FPGA Commands: Start Here**, the beginner command guide.
- `wiki/src/fpga/BKM-fpga.md` — flow and generated-output policy.
- `wiki/src/fpga/quartus/` — synthesis, full-compile, reload, and artifact contracts.
- `wiki/src/fpga/de10_lite/programming.md` — authenticated JTAG programming.

See `wiki/project/root-layout.md` for path ownership.
