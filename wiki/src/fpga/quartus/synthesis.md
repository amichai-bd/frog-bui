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
   root, stage the four MIF inputs, and append generated `MIF_FILE` assignments
   only to the materialized QSF.
6. Run `quartus_map frog_cpu_de10_lite --rev=frog_cpu_de10_lite` from the
   materialized board project directory.
7. Require `output_files/frog_cpu_de10_lite.map.rpt` and write normalized JSON,
   Markdown, and log evidence.

The checked-in QSF is never rewritten during materialization. The generated
project preserves the checked-in `src/` layout so relative QSF and
SystemVerilog-include paths remain valid.

The checked-in QSF sets Quartus's constant-loop limit to 20,000 so elaboration
can initialize the existing 16,384-word IMEM/DMEM arrays. This changes no
memory depth or initialization semantics; a loop-limit error remains a failure.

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

The one-hour synthesis timeout terminates the vendor process tree. A timed-out
Quartus process cannot remain active or publish a late report as current PASS
evidence.
