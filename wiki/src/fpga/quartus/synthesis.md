# Quartus Synthesis Contract

The Python builder owns DE10-Lite analysis and synthesis. The direct automation
command is:

```text
python tools/build/frog_builder.py -quartus_synth -selector c-smoke
python tools/build/frog_builder.py -quartus_synth -selector c-smoke -software_toolchain wsl
```

The equivalent friendly form is:

```text
frog-build -ip frog_cpu -fpga synth -test c-smoke
```

Both forms select the same builder action. There is no independent
`quartus_synth` user tool.

## Execution Contract

The action performs these ordered checks and steps:

1. Validate `src/fpga/rv_cpu/de10_lite/build.yaml`, QPF/QSF/SDC inputs, every
   QSF SystemVerilog source, and recursively referenced SystemVerilog includes.
2. Validate the selected software-image manifest and planned IMEM, DMEM, VGA
   text, and VGA font MIF artifacts, including the explicitly selected native
   or WSL software-toolchain backend.
3. Resolve `quartus_map` on `PATH`. A real run fails before building the image
   if Quartus is unavailable.
4. Build the selected software image with the chosen backend and hash-check its
   successful generated manifest and four MIFs.
5. Materialize a self-contained project mirror under the ignored FPGA output
   root, stage the four source MIF inputs, split each word-wide VGA MIF into four
   little-endian byte-lane MIFs, validate every checked-in `INIT_FILE` binding,
   and append the ten bound `MIF_FILE` assignments only to the materialized QSF.
6. Run `quartus_map frog_cpu_de10_lite --rev=frog_cpu_de10_lite` from the
   materialized board project directory.
7. Require `output_files/frog_cpu_de10_lite.map.rpt` and write normalized JSON,
   Markdown, and log evidence.

The checked-in QSF is never rewritten during materialization. The generated
project preserves the checked-in `src/` layout so relative QSF and
SystemVerilog-include paths remain valid.

The checked-in QSF defines `FROG_QUARTUS`, disables simulation-only
assertions, and selects MAX 10 `SINGLE IMAGE WITH ERAM`, which is required for
initialized embedded RAM. Under that board-only define, IMEM, DMEM, VGA text,
and VGA font storage use explicit MAX 10 `altsyncram` wrappers from the board
directory.
Portable simulation keeps the vendor-neutral behavioral arrays. This boundary
avoids elaborating the large memories into logic while preserving memory depth,
byte enables, Q103H/Q104H holds, and the VGA dual-clock read contract. The IMEM
fetch output is captured inside M9K on the falling edge, preserving the existing
half-cycle from the Q100H address to the next rising-edge decode boundary.
The selected IMEM and DMEM MIFs are passed through checked-in `INIT_FILE`
parameters on their `altsyncram` instances. Each selected 32-bit VGA MIF is
deterministically split into four 8-bit lane MIFs; lane *n* receives bits
`8*n +: 8` from every little-endian source word and binds to the matching VGA
byte-lane primitive. Quartus synthesis must list all ten concrete bound files in
the Analysis & Synthesis RAM Summary rather than `UNUSED`; the builder rejects
a successful command when any lane is missing or Quartus reports MIF-width
truncation. These bindings, together with the MAX 10 ERAM configuration, make
the base full-compile SOF boot the selected image. Issue #33 validates that
explicitly selected compatible base and performs the fitted-database MIF update plus fresh-SOF
assembly documented in `mif-reload.md`.

The software backend defaults to `native`. On a Windows self-hosted machine,
`-software_toolchain wsl` runs the complete RISC-V GCC/binutils image build in
the default WSL distribution, writes the declared artifacts through the mounted
repository, and then returns to native Windows for `quartus_map`. The generated
manifest and every MIF hash form the handoff boundary. WSL failure or incomplete
output stops the action before Quartus executes; there is no fallback PASS.

## Dry Run And Runner Policy

`-dry_run` validates sources, selectors, paths, expected outputs, and command
shape without requiring Quartus, building software, creating `workdir/`, or
writing any project/report/MIF output. JSON dry-run uses schema
`frog.quartus_flow.v1` and reports `status: planned`; it is contract evidence,
not synthesis evidence.

Real synthesis requires Intel Quartus and therefore belongs only on
`runner:self-hosted` as a manual, hardware-licensed-only rung. Hosted CI may run
portable builder/unit/config checks and dry-run validation but must not execute
`quartus_map` or claim synthesis success.

## Acceptance Evidence

A passing real synthesis report has `status: success`, a zero Quartus return
code, no missing required artifacts, the selected software-image identity, the
materialization manifest path, and a present `.map.rpt`. A zero return code
without the report is a failure.

On Windows, the one-hour synthesis timeout contains native Quartus in a
kill-on-close Job Object assigned before the vendor process can spawn children.
When WSL builds the software image, the required `setsid`, GNU `timeout`,
and external `kill` tools place each command in a dedicated Linux process group.
The watchdog kills
and verifies that group after every direct-tool exit as well as at its deadline,
so a parent-exits-first background child cannot publish a late artifact. The
native `wsl.exe` launcher is independently Job-contained.
