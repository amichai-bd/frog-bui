# CPU, UART, MMIO, And VGA Level0 Regression

Level0 is the fast architectural/component gate for normal CPU/UART/VGA RTL,
DV, and software iteration. It should stay small enough for per-PR execution
on a self-hosted or local simulator environment. Its 600-second suite budget
is a planning expectation; the builder enforces each test's checked-in timeout.

Run it with:

```text
python tools/build/frog_builder.py -regression -level level0
```

The manifest selects `uart-debug-smoke`, `mmio-register-smoke`,
`vga-display-smoke`, `cpu-rv32i-smoke`, and `cpu-fibonacci-c-smoke`. The UART test checks packet
monitor/checker and CPU debug bridge behavior. The MMIO test
runs the focused `rv_mmio` component simulation; the CPU test runs the real
`rv32i-smoke` ModelSim flow, including the committed-instruction reference
model, scoreboard, decoder-legality checks, and final testbench summary. The
VGA test covers text/font reads and writes, foreground/background glyph
pixels, raster sync transitions, and synchronized status.

The Fibonacci test builds a freestanding RV32I C image, loads its IMEM/DMEM
content into the real CPU simulation, and requires CPU-written fifth/sixth
values `3`/`5` plus completion signature `0x4649424f`. It is deliberately
independent of UART and VGA.

Run level0 before review for changes to CPU/UART/VGA RTL or DV, the RV32I smoke
image, software display assets, or the reference-model/retirement contract.
Hosted CI validates the manifest;
the real suite remains `required-code` on a registered self-hosted simulator
runner because GitHub-hosted runners do not provide ModelSim.

The manifest runner value is scheduling metadata. The builder reports it but
does not verify runner identity; the selected smoke fails normally if ModelSim
or Questa is unavailable on `PATH`.

Required evidence is exit status zero plus each test's configured summary and
`RESULT: PASS` markers in its per-test log. Hosted `-dry_run` reports every test
as planned and never as executed passes.
