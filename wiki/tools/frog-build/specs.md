# Tool Specification: frog-build

For intent-first FPGA recipes, side-effect tables, diagrams, and the complete
FPGA/UART flag glossary, start with the
[FPGA Command Guide](../../src/fpga/README.md). This page remains the complete
frontend routing contract.

## Quick Start

Run `frog-build` commands from the repository root. Choose the entrypoint for
your shell; the arguments after the entrypoint are the same on every platform.

### Windows / PowerShell

```powershell
# CPU architectural smoke test
cfg\bin\frog-build.cmd -ip frog_cpu -test cpu-rv32i-smoke

# Complete focused RV32I conformance suite
cfg\bin\frog-build.cmd -ip frog_cpu -test cpu-rv32i-conformance

# Fast component/architecture regression
cfg\bin\frog-build.cmd -ip frog_cpu -regress level0

# Broader platform integration regression
cfg\bin\frog-build.cmd -ip frog_cpu -regress level1

# Cumulative conformance-policy regression
cfg\bin\frog-build.cmd -ip frog_cpu -regress level2

# Compile/lint the RTL
cfg\bin\frog-build.cmd -ip frog_cpu -lint rtl

# Preview FPGA synthesis without running Quartus or writing output
cfg\bin\frog-build.cmd -ip frog_cpu -fpga synth -selector c-smoke -dry_run

# Collect project and CI statistics
cfg\bin\frog-build.cmd -ip frog_cpu -stats
```

### Linux / WSL

```sh
# CPU architectural smoke test
cfg/bin/frog-build -ip frog_cpu -test cpu-rv32i-smoke

# Complete focused RV32I conformance suite
cfg/bin/frog-build -ip frog_cpu -test cpu-rv32i-conformance

# Fast component/architecture regression
cfg/bin/frog-build -ip frog_cpu -regress level0

# Broader platform integration regression
cfg/bin/frog-build -ip frog_cpu -regress level1

# Cumulative conformance-policy regression
cfg/bin/frog-build -ip frog_cpu -regress level2

# Compile/lint the RTL
cfg/bin/frog-build -ip frog_cpu -lint rtl

# Preview FPGA synthesis without running Quartus or writing output
cfg/bin/frog-build -ip frog_cpu -fpga synth -selector c-smoke -dry_run

# Collect project and CI statistics
cfg/bin/frog-build -ip frog_cpu -stats
```

Simulation and regression commands require the tools owned by their selected
builder actions. In particular, real RTL simulations require ModelSim or
Questa on `PATH`. Use `-dry_run` when you only want to inspect command
resolution.

## How a `frog-build` Command Is Structured

Friendly commands identify an IP and then select one primary operation. For
example:

```text
frog-build -ip frog_cpu -fpga synth -selector c-smoke -dry_run
```

This means: use the `frog_cpu` configuration, select the FPGA synthesis flow,
use the `c-smoke` software image, and print the resolved Python builder command
without executing it.

| Option | Meaning |
| --- | --- |
| `-ip frog_cpu` | Select the FROG CPU/platform configuration. `rv_cpu` is also accepted. |
| `-test <name>` / `-selector <name>` | Select one registered simulation test or software image. In FPGA/software-image forms, prefer `-selector`; legacy `-test` remains an exact alias. |
| `-regress level0\|level1\|level2` | Select a complete cumulative regression level. |
| `-label <label>` | Run one stable test label from the selected regression level. It requires `-regress`. |
| `-lint [rtl\|dv]` | Compile/check RTL by default, or select the DV compile check. |
| `-software_image` | Build only the selected software/MIF artifacts. It requires `-selector <image>` and does not run Quartus, create a SOF, or touch hardware. |
| `-fpga synth\|full\|reload\|program` | Select a builder-owned FPGA operation. It requires `-selector <image>`. Aliases `full-compile`, `mif-reload`, and `safe-program` are accepted. |
| `-software_toolchain native\|wsl` | For software-image, FPGA synth/full/reload, or a software-backed regression, build the selected software image on the native host (default) or in the default WSL distribution. Programming rejects this option because it consumes authenticated existing artifacts. |
| `-artifact_flow auto\|full\|reload` | For FPGA program only, choose the authenticated SOF evidence source. |
| `-base_selector <image>` | For FPGA reload/program, explicitly choose the registered full-compile fit used as the reload base; default is the target selector. |
| `-quartus_pgm <path-or-name>` | For FPGA program only, override Quartus Programmer executable discovery. |
| `-cable <name-or-index>` | For FPGA program only, resolve ambiguous USB-Blaster discovery. |
| `-stats` | Collect builder-owned project and CI statistics. |
| `-dry_run` | Resolve and print the command without executing the selected action or touching tools/hardware. |
| `-json` | Request machine-readable JSON where supported; JSON dry-run includes the resolved arguments and command. |

Choose exactly one primary operation: `-test`, `-regress`, `-lint`,
`-software_image`, `-fpga`, or `-stats`.

## Choosing A Simulation Or Test

| Test | What It Is For | Exact Builder Mapping |
| --- | --- | --- |
| `uart-debug-smoke` | UART packet, burst, error, monitor/checker, and CPU debug-bridge behavior. | `-uart_debug_smoke` |
| `mmio-register-smoke` | Focused board-register/MMIO reads, writes, masks, and side effects. | `-mmio_smoke` |
| `ps2-keyboard-smoke` | Serialized PS/2 receive, FIFO/MMIO, pop, error, and overflow behavior. | `-ps2_smoke` |
| `regfile-structure-smoke` | Focused x0, all-address, dual-read, Q104H bypass, reset, and unknown-address register-file behavior. | `-regfile_smoke` |
| `vga-display-smoke` | VGA text/font memory, glyph pixels, raster timing, and synchronized status. | `-vga_smoke` |
| `cpu-rv32i-smoke` | Real RV32I architectural CPU simulation with retire/reference checking. | `-rv32i_smoke` |
| `cpu-rv32i-conformance` | Run all eleven matrix-traceable focused RV32I programs. | `-rv32i_conformance -level all` |
| `cpu-dv-compile` | Compile the structured CPU DV testbench with the simulator toolchain. | `-dv_compile -simulator` |
| `csr-trap-smoke` | Focused CSR operations, illegal trap state, counters, suppression, and `mret`. | `-csr_smoke` |
| `c-smoke` | Validate the basic C software-image and DV integration contract. | `-software_image_sim -selector c-smoke` |
| `mmio-basic` | Build and execute the MMIO software image through CPU, memory, MMIO, and VGA RTL checks. | `-software_image_sim -selector mmio-basic` |
| `illegal-trap-runtime` | Build and execute the real Zicsr/trap runtime through SoC RTL and independent retire checking. | `-software_image_sim -selector illegal-trap-runtime` |
| `vga-pixel-smoke` | Build and execute the VGA text/custom-glyph image through CPU/memory/VGA RTL and timed scanout oracles. | `-software_image_sim -selector vga-pixel-smoke` |
| `console-demo` | Build and execute serialized PS2 input, target console translation, and VGA rendering through SoC RTL. | `-software_image_sim -selector console-demo` |

For example, on Linux or WSL:

```sh
cfg/bin/frog-build -ip frog_cpu -test mmio-register-smoke
```

## Choosing A Regression Level

- `level0` is the fast architectural/component gate. It runs the registered
  UART debug, MMIO register, CSR/trap, focused register-file, PS/2 keyboard, VGA
  display, RV32I CPU smoke, and six base conformance programs within a
  1680-second planning budget.
- `level1` includes all of level0 and adds the structured CPU testbench compile,
  three hazards/wrong-path/illegal conformance programs, software-image
  contracts, and five executable SoC software selectors within a 3480-second
  planning budget.
- `level2` includes all of level1 and adds the FENCE/FENCE.I and precise
  alignment-trap programs within a 3780-second planning budget. Issue #39 owns
  the later decision to make this level a required merge gate.

All levels contain simulator-backed work and therefore require a local or
self-hosted ModelSim/Questa environment for real execution. Use `-label` with a
level to select one stable label from that level:

```sh
cfg/bin/frog-build -ip frog_cpu -regress level1 -label mmio-basic-soc-software
```

The authoritative membership and policy are in
[`level0.md`](../../src/dv/regression/level0.md),
[`level1.md`](../../src/dv/regression/level1.md),
[`level2.md`](../../src/dv/regression/level2.md), and
`cfg/ci/dv_regressions.json`.

## Understanding FPGA Commands

This table is a compact routing reference. The
[FPGA Command Guide](../../src/fpga/README.md) is the human landing page for
choosing a flow and understanding its artifacts and hardware effects.

| FPGA Selection | Intended Builder-Owned Operation | Exact Builder Mapping | Board effect |
| --- | --- | --- | --- |
| `synth` | Run FPGA analysis and synthesis for the selected software image. | `-quartus_synth -selector <image>` | None; no final SOF or programming. |
| `full` / `full-compile` | Build a new SOF from RTL and the selected image. | `-quartus_full_compile -selector <image>` | None; does not program. |
| `reload` / `mif-reload` | Refresh initialized memory content in a compatible fit and assemble a new SOF. | `-mif_reload -selector <image>` | None; does not program. |
| `program` / `safe-program` | Program an existing authenticated SOF over USB-Blaster JTAG. | `-safe_program -selector <image>` | Changes the physical FPGA; does not compile. |

Synthesis and full compile execute the implemented builder-owned actions in
normal mode. They require `quartus_map` or `quartus_sh` on a licensed
`runner:self-hosted` machine, build and hash-check the selected software image,
materialize below `workdir/fpga/`, and enforce the reports/SOF documented in
`wiki/src/fpga/quartus/`. On Windows, `-software_toolchain wsl` is an explicit
split-host option: GCC/binutils run in the default WSL distribution, the normal
manifest and MIF hashes are verified, and Quartus then runs natively on Windows.
A WSL failure or incomplete output stops the FPGA action before Quartus. The
flag is rejected outside friendly software-image, FPGA, and software-backed
regression forms; programming rejects it. Direct `-software_image`, `-quartus_synth`,
`-quartus_full_compile`, and `-mif_reload` accept it.
Reload is implemented through the same builder: it requires the explicitly
selected base selector's compatible successful full compile, runs `quartus_cdb --update_mif` then
`quartus_asm`, and requires a fresh SOF. Programming accepts no caller-selected
SOF: it authenticates the exact target full-compile or reload artifact and the reload's recorded base selector,
discovers one unambiguous USB-Blaster (or requires an explicit matching cable),
and accepts success only from a zero-return `quartus_pgm` run with affirmative
configuration evidence and no error text: the legacy `100% (successful)` marker, or both `Configuration succeeded -- <N> device(s) configured` and `Successfully performed operation(s)`. Friendly `-dry_run` only prints
the resolved direct command; direct safe-program dry-run validates identity,
planned builder-owned artifact/report paths, and command shapes without
authenticating artifact contents, discovering hardware, or writing output. Neither form claims board
execution.

## Architecture Boundary

`frog-build` is a human-friendly frontend. `cfg/bin/frog-build` and
`cfg/bin/frog-build.cmd` are thin wrappers around
`tools/build/frog_builder.py`, and friendly forms map to existing direct Python
builder actions.

It is not a separate build backend. The frontend must not independently call
Quartus, simulators, GCC, programming tools, or hardware. Those operations stay
owned by their Python builder actions and repo-local wrappers.

## Complete Command Reference

The tables below preserve the exact compatibility mapping. Replace the leading
`frog-build` with `cfg\bin\frog-build.cmd` on Windows/PowerShell or
`cfg/bin/frog-build` on Linux/WSL when running commands from the repository
root.

### Simulation And Test Selectors

| Friendly Form | Resolved Builder Arguments |
| --- | --- |
| `frog-build -ip frog_cpu -test uart-debug-smoke` | `-uart_debug_smoke` |
| `frog-build -ip frog_cpu -test mmio-register-smoke` | `-mmio_smoke` |
| `frog-build -ip frog_cpu -test ps2-keyboard-smoke` | `-ps2_smoke` |
| `frog-build -ip frog_cpu -test regfile-structure-smoke` | `-regfile_smoke` |
| `frog-build -ip frog_cpu -test vga-display-smoke` | `-vga_smoke` |
| `frog-build -ip frog_cpu -test cpu-rv32i-smoke` | `-rv32i_smoke` |
| `frog-build -ip frog_cpu -test cpu-rv32i-conformance` | `-rv32i_conformance -level all` |
| `frog-build -ip frog_cpu -test csr-trap-smoke` | `-csr_smoke` |
| `frog-build -ip frog_cpu -test cpu-dv-compile` | `-dv_compile -simulator` |
| `frog-build -ip frog_cpu -test c-smoke` | `-software_image_sim -selector c-smoke` |
| `frog-build -ip frog_cpu -test mmio-basic` | `-software_image_sim -selector mmio-basic` |
| `frog-build -ip frog_cpu -test vga-pixel-smoke` | `-software_image_sim -selector vga-pixel-smoke` |
| `frog-build -ip frog_cpu -test console-demo` | `-software_image_sim -selector console-demo` |
| `frog-build -ip frog_cpu -test illegal-trap-runtime` | `-software_image_sim -selector illegal-trap-runtime` |

### Regression, Lint, FPGA, And Statistics

| Friendly Form | Resolved Builder Arguments |
| --- | --- |
| `frog-build -ip frog_cpu -regress level0` | `-regression -level level0` |
| `frog-build -ip frog_cpu -regress level1 -label <label>` | `-regression -level level1 -label <label>` |
| `frog-build -ip frog_cpu -regress level2` | `-regression -level level2` |
| `frog-build -ip frog_cpu -regress level2 -software_toolchain wsl` | `-regression -level level2 -software_toolchain wsl` |
| `frog-build -ip frog_cpu -lint` or `-lint rtl` | `-rtl_compile` |
| `frog-build -ip frog_cpu -lint dv` | `-dv_compile` |
| `frog-build -ip frog_cpu -software_image -selector fpga-demo` | `-software_image -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga synth -selector c-smoke` | `-quartus_synth -selector c-smoke` |
| `frog-build -ip frog_cpu -fpga full -selector fpga-demo` | `-quartus_full_compile -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga full-compile -selector fpga-demo` | `-quartus_full_compile -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga full -selector fpga-demo -software_toolchain wsl` | `-quartus_full_compile -selector fpga-demo -software_toolchain wsl` |
| `frog-build -ip frog_cpu -fpga reload -selector fpga-demo` | `-mif_reload -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga reload -selector snake-game -base_selector fpga-demo` | `-mif_reload -selector snake-game -base_selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga program -selector fpga-demo` | `-safe_program -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow reload -cable 2` | `-safe_program -selector fpga-demo -artifact_flow reload -cable 2` |
| `frog-build -ip frog_cpu -stats` | `-stats_collection` |

## Dry-Run, JSON, Output, And Errors

Normal friendly mode executes the resolved builder action in the same process.
`-dry_run`/`--dry-run` only prints the command and does not execute the selected
action, create output, probe a simulator, call a vendor tool, or touch hardware.
`-json` makes dry-run resolution machine-readable and is forwarded to a normally
executed action.

- Text dry-run reports `PLANNED` first and includes the resolved command
  beginning with `python tools/build/frog_builder.py` under technical details.
- JSON dry-run reports `target`, `ok`, `dry_run`, `resolved_argv`, and `command`.
- Exactly one primary mode is required: test, regression, lint, software image,
  FPGA, or stats.
- `-software_image` and `-fpga` require `-selector <image-selector>`; `-test`
  remains an exact selector alias. `-label` requires `-regress`.
- `-software_toolchain` requires software-image, synth/full/reload FPGA, or
  `-regress` mode in friendly mode; regression propagates it only to
  software-backed child actions, and program mode rejects it.
- `-artifact_flow`, `-quartus_pgm`, and `-cable` require FPGA program mode and
  are forwarded unchanged to `-safe_program`.
- `-base_selector` requires FPGA reload or program mode and is forwarded unchanged.
- Unknown IPs, tests, levels, FPGA flows, flags, missing flag values, and
  conflicting modes return exit code `2` with an actionable error. This applies
  to direct `-quartus_synth`/`-quartus_full_compile`/`-mif_reload`/
  `-safe_program` actions as well as friendly forms.
- Direct FPGA `-h`/`--help` prints action-specific help and performs no
  validation, software build, output invalidation, or vendor execution.
- A resolved action returns its existing builder exit code and canonical JSON unchanged.

Supported IP spellings are `frog_cpu` and the configuration-owned `rv_cpu`.
Generated simulator, FPGA, and statistics outputs retain their owning builder
policies under ignored `workdir/`; command resolution itself creates none.

### Human Text And Canonical JSON

Normal text is a human-facing view layered over the existing report dictionary.
It begins with what happened and `RESULT`. A failure immediately adds `ERROR`
with the actual reason and `FAILED AT` with the stage that stopped. The summary
then gives target/selector, hardware-touch state, selected artifact, a concrete
next action when one is known, and `DETAILS`. Missing implementation-only values
are not expanded into a screen of `null`/`false` text.

Normal Quartus text is the concise summary only. It does not print commands,
generated paths, complete planned/missing artifact inventories, or output tails;
those values remain in canonical `-json` and, after execution starts, in the
current invocation's detailed report/log.

The human state vocabulary is intentionally not Boolean:

| State | Meaning |
| --- | --- |
| `PASS` | Requested work ran or the requested check completed successfully. |
| `FAIL` | Requested work ran or was checked and failed. |
| `PLANNED` | Dry-run validated a plan; the work did not execute. |
| `NOT_RUN` | Work was selected but did not execute, for example after fail-fast. |
| `NOT_CHECKED` | No authoritative check was performed. |
| `NOT_APPLICABLE` | The concept does not apply to this action. |

Renderers must not collapse the last four states into `PASS` or `FAIL`.
Regression dry-run therefore says how many tests were selected and planned,
never `N/N PASS`.

`-json` remains the canonical automation interface. Issue #169 adds no concise
fields to, and removes no fields from, existing JSON dictionaries or versioned
schemas. A schema change requires a separate consumer audit and compatibility
plan. Current consumers include GitHub workflow artifact capture,
`tools/stats/ci_stats.py`, Quartus/software-image handoff code, UART software
image loading, and unit/contract tests.

`DETAILS` is repository-relative and is printed only when the current report
proves that invocation created the path. A stable `*_latest.log` needs its
same-invocation stamped peer; a path listed only by an older or synthetic
payload is suppressed. A real Quartus preflight failure before logging started
reports `DETAILS: NOT_APPLICABLE (failure occurred before a detail log was
created)`. Dry-run always reports `DETAILS: NOT_APPLICABLE` and must not create
reports, logs, projects, artifacts, or stable aliases.

For `safe_program`, `HARDWARE` distinguishes a JTAG programming attempt from a
USB-Blaster discovery-only attempt and from no hardware access. `ARTIFACT`
selects the nested authenticated `sof.path`; `NEXT` uses the programming
backend's remediation or calls out the separate UART sanity check after JTAG
PASS. `DETAILS` accepts only report/log paths listed in that invocation's
`written` evidence.

Human summary formatting never changes exit status, report dictionaries,
versioned schemas, or the content selected by `-json`.

## Validation

```text
python -m unittest tools.build.test_frog_builder.FriendlyBuilderCliTests -v
python tools/build/frog_builder.py --help
python tools/build/frog_builder.py -ip frog_cpu -test mmio-basic -dry_run
python tools/build/frog_builder.py -rv32i_conformance -level all -dry_run -json
python -m unittest tools.build.test_rv32i_conformance -v
python tools/build/frog_builder.py -ip frog_cpu -fpga program -test fpga-demo -dry_run -json
python tools/build/frog_builder.py -safe_program -selector fpga-demo -dry_run -json
```

## Issue #133 RTL Structure Output

`frog-build -ip frog_cpu -lint rtl` runs the builder's structural checker as
part of `-rtl_compile`. JSON includes the stable structural report and geometry
results. This portable source check is distinct from the self-hosted simulator
and future builder-owned Quartus evidence; it never claims RAM inference.


## Memory-Map Actions

`-memory_map_check [-json]` is a hosted, read-only action returning
`frog.memory_map_report.v1`. It validates `frog.memory_map.v1`, semantic
cross-layer constraints, and all declared generated consumers. Any other flag
is usage exit 2; contract/drift failure is exit 1; success is exit 0.

`-memory_map_generate [-json]` validates first and deterministically rewrites
only the declared RTL/C/linker generated boundaries. JSON reports the normalized
model hash and changed paths. Config QA, RTL compile, and software-image paths
invoke check semantics internally so a stale map cannot false-PASS. The detailed
schema and Issue #33 handoff live in `wiki/cfg/memory-map.md`.
