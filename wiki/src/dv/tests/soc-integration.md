# SoC Software Integration Tests

## Purpose

SoC integration tests execute a generated freestanding software image through
the committed CPU, memory subsystem, MMIO, and display-memory RTL. They are
level1 confidence tests: component tests own exhaustive protocol corner cases,
while these tests prove that the assembled platform runs ordinary compiled code
and produces declared architectural effects.

## Executable Test

`mmio-basic` is the first executable selector. The builder:

1. builds the checked-in software manifest, or verifies a prebuilt generated
   manifest plus every recorded source and artifact SHA-256;
2. converts the little-endian IMEM, DMEM, VGA text, and VGA font binaries into
   `$readmemh` inputs and poisons storage before loading them;
3. loads IMEM through the public debug/image-load BFM and loads the other three
   generated memories into the instantiated memory subsystem;
4. releases the CPU and compares every committed retire event with the
   independent RV32I reference model; and
5. stops on the declared DMEM signature write, then checks the signature,
   LEDR, HEX0-HEX5, and VGA text-color state.

The stable command is:

```text
python tools/build/frog_builder.py -software_image_sim -selector mmio-basic
```

For a local split-host setup, build on the RISC-V toolchain host and run:

```text
python tools/build/frog_builder.py -software_image_sim -selector mmio-basic -prebuilt
```

`-prebuilt` never trusts an arbitrary binary: the generated manifest must name
the selector, report success, remain inside the repository, and match current
checked-in source hashes and every artifact hash. The normal self-hosted
regression builds and simulates in one invocation.

## Pass And Failure Contract

A pass requires all of the following:

- all four generated memory images contain their derived sentinel values after
  poisoned initialization;
- every retire event is supported and matches PC, instruction, register, and
  memory/MMIO fields from the reference model;
- the program writes `0x4d4d494f` to canonical region `dmem` at offset zero;
- LEDR is `0x155`, HEX0-HEX5 are `3f 06 5b 4f 66 6d`, and VGA text color is
  `0xf4`; and
- the transcript contains `SoC software TB summary:` and `RESULT: PASS` with
  zero errors.

Missing images, stale prebuilt artifacts, unsupported retired instructions,
timeouts, a failure signature, or mismatched side effects fail the action. A
dry-run reports `planned`; contract-only selectors do not claim simulation.

## Boundary

This test proves CPU execution, committed-retire comparison, DMEM, writable
board MMIO, VGA color MMIO, and loading of VGA text/font image regions. It does
not claim physical display output, live UART/PS2/switch/key traffic, FPGA
compilation, programming, or hardware behavior.
