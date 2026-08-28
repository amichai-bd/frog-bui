# Python Builder And Bootstrap Checks

This page defines the Python builder and bootstrap-check contract. The builder
owns build, simulation, software-image, regression, FPGA, statistics, and
Wiki-generation flows, beginning with the hosted-safe bootstrap target and
target taxonomy extended by later work.

Use this page when deciding how GitHub, CI, runners, builder checks, branches, or PR evidence should behave. Focus on which work belongs on hosted runners, which work needs self-hosted resources, and what proof reviewers need.


Governing BKMs: `wiki/devops/BKM-gh.md`, `wiki/tools/BKM-tools.md`.
Governing skills: `.agents/skills/python-builder-ci/SKILL.md`,
`.agents/skills/python-tool-coder/SKILL.md`.

## Ownership

| Path | Role |
| --- | --- |
| `tools/build/` | Python builder project and CLI implementation. |
| `tools/ci_check/` | Bootstrap and policy checks used by CI, including the host dependency check called by the builder. |
| `cfg/bin/` | Repo-local wrapper entrypoints, including `frog-build`. |
| `cfg/ci/` | CI helper inputs and hosted-check configuration. |
| `cfg/ip.yaml` | Builder-owned IP, target selector, tool, and artifact policy seed. |
| `cfg/memory_map.yaml` | Builder-owned enforceable canonical model consumed through `tools.build.memory_map`. |

The bootstrap target depends only on the Python standard library and checked-in
configuration so it runs on hosted CI without installing simulation, software,
or FPGA toolchains.

The wiki generator's pinned Markdown dependency is imported lazily only when
`-wiki_generation` is selected, so bootstrap and unrelated builder actions keep
that standard-library-only contract.

## Entrypoints

The repo-local wrapper is the normal automation contract:

```text
cfg/bin/frog-build <action> [flags]
```

On Windows, use `cfg\bin\frog-build.cmd` or place `cfg/bin` on `PATH`. Both
wrappers invoke:

```text
python tools/build/frog_builder.py <action> [flags]
```

## Implemented Actions

| Action | Runner | Behavior |
| --- | --- | --- |
| `-bootstrap` | hosted | Run host dependency check and config QA. |
| `-host_check` | hosted | Run the existing host dependency report. |
| `-config_qa` | hosted | Validate builder-owned config seeds. |
| `-rtl_compile` | hosted/self-hosted local | Run the bootstrap RTL package/macro static check; with `-simulator`, compile a generated smoke module if `vlib`/`vlog` are on `PATH`. |
| `-dv_compile` | hosted/self-hosted local | Validate the structured CPU, UART, PS2, and SoC TB source contracts; with `-simulator`, compile their sources using `vlib`/`vlog`. |
| `-mmio_smoke` | self-hosted local | Compile and execute `tb_mmio_smoke` with `vlib`/`vlog`/`vsim`; `-dry_run` validates the checked-in command contract without claiming simulation passed. |
| `-csr_smoke` | self-hosted local | Compile and execute the focused CSR legality, trap/`mret`, reset, counter inhibit/rollover/stall/debug-hold, and LFSR test. |
| `-ps2_smoke` | self-hosted local | Compile and execute asynchronous serialized PS2 receive, FIFO/MMIO counts/pop/clear priorities, error, disable, partial-write, and overflow coverage with a 120-second simulation timeout; `-dry_run` validates the contract without claiming simulation passed. Help is side-effect free and unknown flags are usage errors. |
| `-uart_debug_smoke` | self-hosted local | Compile and execute UART packet monitor/checker and CPU debug-bridge coverage; `-dry_run` validates the contract without claiming simulation passed. |
| `-software_image` | hosted dry-run / local toolchain | Validate or build deterministic ELF, debug sidecars, BIN/HEX, IMEM/DMEM/VGA-text/VGA-font MIF, and manifest artifacts for a software selector. `-software_toolchain wsl` explicitly selects the default WSL distribution on Windows. |
| `-vga_smoke` | self-hosted simulator | Run the directed VGA text/font memory, glyph-pixel, raster-timing, and status simulation. |
| `-regfile_smoke` | self-hosted simulator | Run focused x0, every-address, dual-read, Q104H bypass, reset, and unknown-address register-file simulation. |
| `-software_image_sim` | self-hosted simulator | `c-smoke`, `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo` build and run through the reusable SoC RTL harness. Fresh and `-prebuilt` images verify manifest/selector/source/header/linker/map/artifact hashes. If the native compiler is absent, normal execution may use that verified prebuilt fallback; compile or input failures never do. |
| `-rv32i_conformance -level level0|level1|level2|all` | hosted dry-run / self-hosted simulator | Validate the eleven focused suite descriptors and generated-image plans, or cross-compile and execute the selected programs through the SoC RTL harness and independent retire model. |
| `-quartus_synth` | self-hosted Quartus | Build the selected image natively or with explicit WSL, materialize the DE10-Lite project, and run native `quartus_map`; require the synthesis report. |
| `-quartus_full_compile` | self-hosted Quartus | Build the selected image natively or with explicit WSL, materialize the DE10-Lite project, and run native `quartus_sh --flow compile`; require map/fit/timing/flow reports and the SOF. |
| `-regression -level level0|level1|level2` | self-hosted | Expand the checked-in cumulative platform manifest, run selected labels with per-test timeouts, and collect logs. |
| `-stats_collection` | hosted | Normalize configured builder JSON into reviewer-facing JSON and Markdown CI statistics. |
| `-wiki_generation` | hosted | Validate or generate the static wiki site from approved checked-in Markdown; requires Python 3.9+ and the pinned dependency in `tools/wiki_creator/requirements.txt`. |
| `-list_targets` | hosted | List implemented and planned target families. |

Common flags are `-tag <tag>`, `-json`, `-dry_run`, and `-h`/`--help` where
the action supports them. Software-image and implemented FPGA actions also
accept `-software_toolchain native|wsl`; `native` is the default.

## Friendly Command Mapping

Issue #29 adds friendly forms to the same Python entrypoint; the shell and
Windows wrappers remain thin. A friendly command begins with `-ip frog_cpu`
or `-ip rv_cpu` and selects exactly one test, regression, lint, software-image,
FPGA, or stats mode. `-selector` is the beginner-facing FPGA/software-image
spelling; the historical `-test` form remains an exact alias. FPGA
`full-compile`, `mif-reload`, and `safe-program` are descriptive aliases for
`full`, `reload`, and `program`. Programming-specific artifact, executable,
and cable options are forwarded only to `-safe_program`. The complete
compatibility table is `wiki/tools/frog-build/specs.md`; intent-first commands
and side effects are in `wiki/src/fpga/README.md`.

Normal mode executes the resolved direct action. `-dry_run` prints the exact
`python tools/build/frog_builder.py ...` command without running it; `-json`
provides structured resolution output. FPGA mappings resolve only to the
builder-owned targets and never call vendor tools directly. Synthesis, full
compile, MIF reload, and safe USB-Blaster programming are implemented.

The direct host-check command remains available for debugging:

```text
python tools/ci_check/host_check.py -tag <tag>
```

## Build Graph Seed

The issue #6 graph now includes implemented hosted, simulator, software-image,
and builder-owned Quartus/reload targets plus planned later families:

| Target | Family | Status | Runner |
| --- | --- | --- | --- |
| `bootstrap` | config QA | implemented | hosted |
| `host_check` | config QA | implemented | hosted |
| `config_qa` | config QA | implemented | hosted |
| `rtl_compile` | RTL compile/static | implemented bootstrap static check with optional local simulator compile flag | hosted/self-hosted local |
| `dv_compile` | DV compile | implemented structured CPU/UART/PS2/SoC source and simulator compile | self-hosted |
| `mmio_smoke` | DV smoke | implemented directed component simulation | self-hosted |
| `ps2_smoke` | DV smoke | implemented serial/FIFO/MMIO component simulation | self-hosted |
| `csr_smoke` | DV smoke | implemented CSR/trap/counter/`mret` simulation | self-hosted |
| `uart_debug_smoke` | DV smoke | implemented packet/bridge simulation | self-hosted |
| `vga_smoke` | DV smoke | implemented text/font/pixel/timing/status simulation | self-hosted |
| `software_image` | software image | implemented deterministic RV32I artifact build; dry-run needs no toolchain | hosted |
| `software_image_sim` | software-image simulation test | implemented executable `c-smoke`, `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo` SoC tests | self-hosted |
| `rv32i_conformance` | focused RV32I conformance | implemented eleven-program suite with hosted descriptor dry-run and self-hosted execution | hosted/self-hosted |
| `regression` | regression suite | implemented for cumulative platform level0/level1/level2, including the focused register-file and RV32I conformance gates | self-hosted |
| `isa_coverage_report` | ISA/coverage report | planned | hosted later |
| `quartus_synth` | Quartus synthesis | implemented project materialization, selected-image staging, `quartus_map`, and report checks | self-hosted |
| `quartus_full_compile` | Quartus full compile | implemented project materialization, selected-image staging, complete flow, report checks, and SOF check | self-hosted |
| `mif_reload` | MIF reload | implemented explicit fitted-base compatibility check, fitted-database update, assembler, and fresh-SOF checks | self-hosted |
| `safe_program` | safe programming | implemented authenticated artifact selection, USB-Blaster discovery, strict Quartus proof, and normalized status | self-hosted |
| `stats_collection` | stats collection | implemented JSON/Markdown CI report | hosted |
| `wiki_generation` | wiki generation | implemented | hosted |

Later issues may change a planned target to implemented only through
`tools/build/`, `cfg/bin/frog-build`, and the relevant checked-in `cfg/` inputs.
Do not add standalone Quartus, simulator, programming, or stats user entrypoints.

The platform regression target reads `cfg/ci/dv_regressions.json`; `-level` is
required and supports `level0`, `level1`, and `level2`. `-label` selects one
stable label from the expanded level. Both `-dry_run` and `-dry-run` validate commands
without executing or writing logs, and `-json` emits structured results. Normal
execution has fixed fail-fast behavior on timeout, nonzero exit, or a missing
required output marker. It consumes `reporting.output_root`, currently
`workdir/regression`, and writes `<level>/<label>.log` below it.

Executed runs also write `<level>/summary.json` using
`frog.regression_summary.v1` and `<level>/summary.md`. Both retain overall
counts and log pointers. A failure identifies the label, selector/software
image, optional seed, manifest/config, exact command, reason, log, preserved
artifacts, and configuration-owned next debug surface. Dry-run continues to
write no logs or summaries.

`runtime_budget_seconds` is a planning expectation, not an enforced aggregate
timeout. Each test's `runner` is CI-scheduling metadata that the builder reports
without verifying runner identity; simulator-backed actions require ModelSim or
Questa on `PATH`. Published summary fields belong to the statistics contract
below rather than the regression-selection manifest.

The Issue #20 statistics action consumes the report paths in
`cfg/ci/stats_collection.json`. It distinguishes executed checks from
`dry-run-contract` regression selection, counts nested regression tests as
passed, validated, failed, or planned, and writes `ci-stats.json` plus
`ci-stats.md` below `workdir/reports/ci-stats/`. Contract-only validation is
reported separately and never inflates executed pass totals. Missing required
input makes the action fail after writing a diagnostic report. Missing declared
output and required skipped reports also fail; planned/skipped tests are
counted separately from passes.
The hosted workflow uploads that directory as
`ci-stats-<run-id>` for 14 days.

The `rtl_compile` target always runs a hosted bootstrap static check. It
validates static RTL requirements and runs the token-aware `frog.rtl_structure_report.v1`
checker over synthesized RTL/FPGA wrapper sources, including package, hierarchy, array,
exception, CDC, and MAS/ledger diagnostics
required by the early RTL issues. With `-simulator`, the same builder-owned
target also tries to compile `rv_pkg.sv`
and an `rv_cpu` smoke instance with the baseline fetch/decode/execute modules
in a local temp mirror when `vlib` and `vlog` are available. Hosted CI machines
without simulator tools pass or fail based on the static source contract.
The decode-control type marker is the single name `t_dec_ctrl`.

Human-facing text output for `-rtl_compile`, `-dv_compile -simulator`,
simulator smoke actions (`-rv32i_smoke`, `-mmio_smoke`, `-ps2_smoke`,
`-uart_debug_smoke`), `-rv32i_conformance`,
and `-regression` colors `PASS` green, `FAIL` red, and `PLANNED` yellow when
stdout is a TTY and `NO_COLOR` is unset. Use `FORCE_COLOR=1` to force ANSI
colors in redirected contexts. Terminal output summarizes static checks and
testbench summary markers instead of dumping absolute file paths. Smoke actions
reprint the TB summary line from the simulator so regression
`required_log_markers` keep working. When a simulator/compile/regression path
runs, the builder writes a full transcript under
`workdir/builder-logs/<action>_latest.log` (timestamped copies are retained on
disk) and prints only that latest log path. Failures print a short extracted
error or marker summary; `-json` remains uncolored and includes `log_latest` /
`log_path` / `error_lines` when present.

Focused unit tests that mock simulator commands also mock transcript attachment;
synthetic command results must never replace reviewer-facing `*_latest.log`
evidence from an executable simulator run.

### Human Summary Layer And Consumer Audit

All normal-text builder results, including delegated host and wiki actions, lead
with what happened, an explicit state, target/selector, board-touch state,
selected artifact, next action, and a repository-relative `DETAILS` path when
one exists. `PASS`, `FAIL`, `PLANNED`, `NOT_RUN`, `NOT_CHECKED`, and
`NOT_APPLICABLE` are separate states. In particular, successful plan validation
is `PLANNED`, not execution `PASS`.

A failure places its actual `ERROR` and the inferred or reported `FAILED AT`
stage immediately below `RESULT`. Quartus normal text is summary-only: planned
or missing artifact inventories, command lines, generated paths, and raw output
tails stay in `-json` and in the current report/log after execution starts. A
missing Quartus executable therefore names the preflight stage, says compilation
did not start, and gives the concrete PATH remediation without listing outputs
that could not have been produced.

The canonical dictionaries emitted by `-json` are unchanged. The Issue #169
audit found these machine consumers:

| Consumer | Contract used |
| --- | --- |
| `.github/workflows/ci.yml` | Captures builder `-json` output for bootstrap, memory-map, RTL, regression, software-image, and wiki artifacts. |
| `tools/stats/ci_stats.py` and `cfg/ci/stats_collection.json` | Read `ok`, `result`/`status`, nested tests/counts, and report/log paths from configured JSON reports. |
| `tools/build/quartus_flow.py` | Reads the generated software-image manifest/schema and exact artifact paths before Quartus actions. |
| `tools/uart_ctrl/uart_ctrl.py` | Reads generated software-image manifest artifacts; it does not parse human builder text. |
| Builder, Quartus, stats, host, wiki, and workflow contract tests | Assert existing fields, schemas, state meanings, dry-run writes, and CLI JSON shapes. |

No repository consumer parses the human terminal prose. Therefore readability is
implemented as a text-only projection of the canonical report rather than a
schema rewrite or a second concise JSON schema.

A stable latest log is printed only when the same report contains its unique
stamped peer, or when the exact log path is listed among files written by that
invocation. Generated summary/report paths likewise come from the current
report. This prevents a preflight failure, mocked result, or dry-run from
referencing an older invocation's `*_latest.log`. Dry-run remains write-free
and always prints `DETAILS: NOT_APPLICABLE`.

A real Quartus failure before the detail log exists instead prints `DETAILS:
NOT_APPLICABLE (failure occurred before a detail log was created)`; once Quartus
execution produces evidence, `DETAILS` prefers that invocation's log path.

For `safe_program`, the human summary derives board contact from the nested
discovery/programming attempt evidence, selects the nested authenticated
`sof.path` as the important artifact, uses the backend remediation as the next
action, and exposes only report/log paths listed by that invocation.

## Quartus Build, Reload, And Safe Programming

The direct commands are:

```text
python tools/build/frog_builder.py -quartus_synth -selector c-smoke
python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo
python tools/build/frog_builder.py -quartus_synth -selector c-smoke -software_toolchain wsl
python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo -software_toolchain wsl
python tools/build/frog_builder.py -mif_reload -selector fpga-demo
python tools/build/frog_builder.py -mif_reload -selector fpga-demo -software_toolchain wsl
python tools/build/frog_builder.py -safe_program -selector fpga-demo
```

Each action validates `src/fpga/rv_cpu/de10_lite/build.yaml`, checked-in
QPF/QSF/SDC and source/include dependencies, and the selected software-image
contract. A real run invalidates the exact selector/flow output before resolving
the required Quartus executable, then compiles and hash-checks the image and
materializes a source-tree mirror plus all four MIFs under:

```text
workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/
```

The optional WSL backend is a supported Windows split-host configuration. The
builder invokes the complete RISC-V GCC/binutils set in the default WSL
distribution and writes the normal artifacts into the mounted Windows
worktree. It then verifies the successful generated manifest, selector, path
containment, and MIF SHA-256 values before materialization. `quartus_map` or
`quartus_sh` still runs natively on Windows from `PATH`. A missing tool, failed
WSL command, incomplete manifest, or hash mismatch stops the action; there is no
prebuilt fallback and no weakened PASS condition.

`quartus_synth` runs `quartus_map` and requires the `.map.rpt`.
`quartus_full_compile` runs `quartus_sh --flow compile` and requires `.map.rpt`,
`.fit.rpt`, `.sta.rpt`, `.flow.rpt`, and `frog_cpu_de10_lite.sof`. A nonzero
return code, a missing output, or explicit timing-failure/negative-slack evidence
fails the action. The normalized JSON records the machine timing decision.

`mif_reload` defaults to the target selector's successful current full-compile;
`-base_selector` may explicitly choose another registered compatible fit. It
records the target and fitted-base selectors in the report/materialization. It
authenticates complete project/database and
required-artifact fingerprints, independently rechecks timing/RAM reports, and
rechecks the isolated base copy. Every staged MIF remains bound to the generated
image manifest. It deletes copied assembler/SOF evidence and runs
`quartus_cdb --update_mif` followed by `quartus_asm`. Exactly ten unique
affirmative processed-MIF records, a zero-error assembler report, and a
nontruncated fresh SOF are mandatory; warnings/path mentions, missing or extra
bindings, interrupted commands, and unchanged SOF content after a changed
payload fail. Issue #33 performs no board programming. The detailed
explicit-base, isolation, false-PASS, and safe-program handoff contract is
`wiki/src/fpga/quartus/mif-reload.md`.

`safe_program` accepts no SOF path. It selects the exact builder-declared
full-compile or reload SOF, reuses their current compatibility/evidence checks,
takes an exact-hash private snapshot under an exclusive selector lock, re-hashes
source and snapshot evidence before programming, discovers an unambiguous
USB-Blaster with `quartus_pgm -l`, and requires zero exit plus the Programmer
success banner and either `100% (successful)`, or both `Configuration succeeded -- <N> device(s) configured` and `Successfully performed operation(s)`. It writes
`frog.fpga_program.v1` JSON/Markdown/log evidence below the selector's
`safe_program/reports/` root. UART ping is a separate post-program verdict.
Executed actions write `frog.quartus_flow.v1` JSON, Markdown, and the complete
Quartus log below the flow's `reports/` directory, plus a
`frog.quartus_materialization.v1` source/MIF hash record; reload instead writes
`frog.mif_reload_materialization.v1` with base and replacement evidence.
Generated projects, MIFs, databases, reports, and SOFs remain ignored output.
The detailed FPGA contract is in `wiki/src/fpga/quartus/`.

Before every real action, the builder invalidates the prior exact selector/flow
output. An early configuration, tool-resolution, or software-build failure
cannot leave an older PASS report or SOF looking current.

Direct `-dry_run` validates the entire path/selector/output/command contract
without requiring Quartus or a compiler and without writing `workdir/`. Friendly
`-dry_run` prints the resolved builder action and likewise performs no action.
Direct `--help` is side-effect free; unknown flags and missing option values
return usage exit code `2` without launching a licensed flow. Real flows require
`runner:self-hosted`; a missing `quartus_map`, `quartus_sh`, `quartus_cdb`, or
`quartus_asm` returns an actionable operational failure instead of a hosted pass.

## Host Dependency Check

### Report Fields

Each tool row reports:

| Field | Meaning |
| --- | --- |
| name | Logical tool name. |
| requirement | `now` (needed for hosted bootstrap) or `later` (optional there, but required when its owning self-hosted action is selected). |
| path | Discovered executable path, or empty when missing. |
| version | First line of the tool's version output when available. |
| status | `ok`, `missing`, `missing (optional)`, or `outdated`. |
| remediation | Actionable install/PATH/runner guidance when not `ok`. |

### Requirement Classes

| Class | Examples | Failure Behavior |
| --- | --- | --- |
| `now` | `python` (>= 3.8), `git` | Missing or outdated fails the check (exit `1`). |
| `later` | Questa `vsim`, Quartus `quartus_sh`/`quartus_pgm`, RISC-V `*-elf-gcc` | Missing is reported but does not fail the hosted bootstrap check; an implemented action that owns the tool rejects a real run when it is absent. |

### Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Action succeeded, or dry-run completed. |
| `1` | Operational failure such as missing required-now tool or invalid config seed. |
| `2` | Usage error, no action, or unsupported action. |

## CI Integration And Runner Policy

The builder bootstrap runs on the default hosted runner (`runner:hosted`) in
`.github/workflows/ci.yml`:

```text
python3 tools/build/frog_builder.py -bootstrap -tag ci
```

Hosted Linux provides the required-now tools, so the host-check step passes;
required-later tools are reported as optional and do not fail hosted CI. This
classification does not make them optional for an owning action: real Quartus
runs fail before materialization when their executable is absent.
Licensed/local tool presence (Questa, Quartus, board access) is validated only
where those flows run, on `runner:self-hosted`, per `wiki/devops/BKM-gh.md`.

A failing check prints the missing tool, its requirement class, and remediation,
and exits nonzero so CI surfaces the broken dependency instead of silently
passing.

## Config Ownership

`cfg/ip.yaml` is the checked-in seed for IP names, source roots, RTL filelist
locations, DV roots, regression manifest directories, software-image test
directories, FPGA targets, CI selector metadata, tool classes, and artifact
policy. Generated filelists may be written under `workdir/build/`; checked-in
manifests and specs stay under `cfg/`, `src/`, `tools/`, and `wiki/`.

`cfg/memory_map.yaml` is the checked-in seed for IMEM, DMEM, MMIO,
UART/debug-visible regions, VGA text memory, VGA font memory, and register
offsets. RTL, SW, DV, and FPGA specs must consume this map instead of
duplicating address constants.

## Source And Generated Artifacts

Committed source includes wrappers, builder code, checked-in config, source
trees, and wiki specs. Generated output stays out of source control:

| Artifact | Policy |
| --- | --- |
| Builder caches and local package output | Ignored under `workdir/` or tool cache directories. |
| Generated filelists/manifests | Ignored when created under `workdir/build/`; checked-in seeds live under `cfg/` or `wiki/`. |
| Logs and test reports | Ignored under `workdir/testlogs/`, `workdir/builder-logs/`, or retained as CI artifacts. |
| MIF/SOF and Quartus reports | Ignored under `workdir/fpga/` or vendor output directories. |
| `workdir/` | Local scratch and generated working output, never source by default. |

## Validation

| Command | Expected |
| --- | --- |
| `python tools/build/frog_builder.py -bootstrap -tag local` | Hosted-safe bootstrap report; exit `0` when required-now tools and config seeds are present. |
| `python tools/build/frog_builder.py -bootstrap -tag local -json` | Valid JSON with `ok`, `steps`, and `targets`. |
| `python tools/build/frog_builder.py -config_qa` | Config seed validation; exit `0` when required markers are present. |
| `python tools/build/frog_builder.py -rtl_compile` | Bootstrap RTL package/macro static check. |
| `python tools/build/frog_builder.py -rtl_compile -json` | Valid JSON with target, mode, source checks, simulator-compile status, and command results when run. |
| `python tools/build/frog_builder.py -rtl_compile -simulator` | Runs the static check and attempts the local `vlib`/`vlog` smoke compile; writes `workdir/builder-logs/rtl_compile_*.log` and prints a log link. |
| `python tools/build/frog_builder.py -dv_compile` | Runs hosted-safe structured CPU TB source and component checks. |
| `python tools/build/frog_builder.py -dv_compile -simulator` | Compiles the structured CPU TB when local `vlib`/`vlog` are available. |
| `python tools/build/frog_builder.py -mmio_smoke -dry_run` | Validates the MMIO smoke source, selector, and builder command without running a simulator. |
| `python tools/build/frog_builder.py -mmio_smoke` | Compiles and runs `tb_mmio_smoke` with ModelSim/Questa and requires its summary and `RESULT: PASS` markers. |
| `python tools/build/frog_builder.py -ps2_smoke -dry_run` | Validates PS2 RTL, descriptor, testbench, and command wiring without running a simulator. |
| `python tools/build/frog_builder.py -ps2_smoke` | Compiles and runs `tb_ps2_keyboard_smoke` with ModelSim/Questa and requires its summary and `RESULT: PASS` markers. |
| `python tools/build/frog_builder.py -uart_debug_smoke -dry_run` | Validates UART/debug RTL, descriptor, monitor, checker, and command wiring without running a simulator. |
| `python tools/build/frog_builder.py -uart_debug_smoke` | Compiles and runs `tb_uart_debug_smoke` with ModelSim/Questa and requires its summary and `RESULT: PASS` markers. |
| `python tools/build/frog_builder.py -regression -level level0 -dry_run` | Validates and expands the fast platform manifest without running tests or writing logs. |
| `python tools/build/frog_builder.py -rv32i_conformance -level all -dry_run -json` | Validates all eleven descriptors, exact level membership, memory-map binding, and generated-image plans without tools or writes. |
| `python tools/build/frog_builder.py -rv32i_conformance -level level2 -software_toolchain wsl` | Cross-compiles and runs the focused fence/alignment programs with native ModelSim/Questa and requires both program signatures plus exact trap counts. |
| `python tools/build/frog_builder.py -csr_smoke` | Runs 98 focused CSR/trap/counter/`mret` checks on ModelSim/Questa. |
| `python tools/build/frog_builder.py -regression -level level0` | Runs UART, MMIO, CSR, focused register-file, PS2, VGA, RV32I smoke, and six base conformance programs within the 1680-second planning budget. |
| `python tools/build/frog_builder.py -regression -level level1 -dry_run -json` | Reports the level0-inclusive broader suite and exact commands as JSON. |
| `python tools/build/frog_builder.py -regression -level level2 -dry_run -json` | Reports the cumulative conformance-policy suite and exact commands as JSON. |
| `python tools/build/frog_builder.py -regression -level level2 -software_toolchain wsl` | Cross-compiles every software-backed child with WSL and runs native ModelSim/Questa without requiring manually prebuilt images. |
| `python tools/build/frog_builder.py -regression -level level1 -label cpu-dv-compile -dry_run` | Selects one exact stable label after level expansion. |
| `python -m unittest tools.build.test_frog_builder.RegressionRunnerTests -v` | Validates pass/failure summaries, log pointers, software-image/config context, next-debug guidance, and timeout diagnostics. |
| `python -m unittest tools.build.test_frog_builder -v` | Proves timeout diagnostics use the configured timeout value. |
| `python -m unittest tools.build.test_rv32i_conformance -v` | Validates suite uniqueness and level membership, shared-default inheritance, duplication rejection, builder expansion, and write-free dry-run behavior. |
| `python tools/build/frog_builder.py -software_image -selector <name>` | Also builds `illegal-trap-runtime` as `rv32i_zicsr`; fails actionably if the RISC-V toolchain is absent. |
| `python tools/build/frog_builder.py -software_image -selector c-smoke -software_toolchain wsl -json` | On Windows, builds the real image with the default WSL distribution and records `toolchain_backend: wsl`; all required outputs and hashes remain mandatory. |
| `python tools/build/frog_builder.py -software_image -selector <name> -dry_run` | Validates every manifest source, linker script, memory map, selector descriptor, and artifact plan without requiring the toolchain or writing output. |
| `python -m unittest tools.build.test_software_image -v` | Checks little-endian MIF conversion, native/WSL discovery and path translation, missing-toolchain diagnostics, and the `nm` to `objdump -t` fallback. |
| `python tools/build/frog_builder.py -software_image_sim -selector mmio-basic` | Builds the image, converts all four memory binaries, runs the SoC testbench, and requires retire-reference, signature, side-effect, summary, and PASS checks. |
| `python tools/build/frog_builder.py -software_image_sim -selector c-smoke` | Builds and executes platform/console self-checks with retire comparison, passing signature, and final bounded VGA oracles. |
| `python tools/build/frog_builder.py -software_image_sim -selector illegal-trap-runtime` | Builds/runs all six CSR encodings and three recoverable illegal traps with independent retire, exact trap count, signature, and LEDR checks. |
| `python tools/build/frog_builder.py -software_image_sim -selector vga-pixel-smoke` | Builds/runs the VGA image with hash/load, retire, text/font/color, pixel, blanking, sync-width, and CPU-domain status checks. |
| `python tools/build/frog_builder.py -software_image_sim -selector console-demo` | Builds/runs the console image with serialized PS2 input, malformed-entry recovery, retire, signature, rendered text/color, and final PS2 state checks. |
| `python tools/build/frog_builder.py -software_image_sim -selector mmio-basic -prebuilt` | Verifies the generated manifest plus current selector/source/header/linker/map/artifact SHA-256 values before split-host simulation; stale or escaping paths fail. |
| `python tools/build/frog_builder.py -software_image_sim -selector <name> -dry_run -json` | Valid JSON with planned selector, source, testbench, and image dependency checks and no simulation claim. |
| `python tools/build/frog_builder.py -quartus_synth -selector c-smoke -dry_run -json` | Write-free validation with `status: planned`, exact `quartus_map` command, generated path, and required synthesis report. |
| `python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo -dry_run -json` | Write-free validation with exact full-compile command plus map/fit/timing/flow report and SOF paths. |
| `python tools/build/frog_builder.py -quartus_synth -selector c-smoke` | On a licensed self-hosted machine, materializes the project, runs synthesis, and requires `frog_cpu_de10_lite.map.rpt`. |
| `python tools/build/frog_builder.py -quartus_synth -selector c-smoke -software_toolchain wsl` | Builds the image with WSL GCC/binutils, verifies the handoff, runs native Windows Quartus synthesis, and requires the map report. |
| `python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo` | On a licensed self-hosted machine, runs the complete flow and requires all declared reports, accepted timing evidence, and `frog_cpu_de10_lite.sof`. |
| `python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo -software_toolchain wsl` | Builds the image with WSL, runs native Windows full compile, and enforces return code, required reports, timing evidence, and SOF. |
| `python tools/build/frog_builder.py -mif_reload -selector fpga-demo -dry_run -json` | Write-free reload plan names the default target-selector base path, both vendor commands, materialization, assembler report, and SOF without claiming compatibility was checked. |
| `python tools/build/frog_builder.py -mif_reload -selector snake-game -base_selector fpga-demo -software_toolchain wsl` | On the split host, builds Snake in WSL, verifies the explicitly selected native `fpga-demo` full compile, updates all fitted MIFs with native Quartus, and assembles a fresh target-owned SOF. |
| `python tools/build/frog_builder.py -safe_program -selector fpga-demo -dry_run -json` | Write-free plan validates identity, selector, builder-only SOF/report paths, and discovery/program command shapes; status remains planned. |
| `python tools/build/frog_builder.py -safe_program -selector fpga-demo` | On a hardware-capable self-hosted machine, authenticates the selected SOF, discovers one USB-Blaster, programs through JTAG, and requires strict configuration success evidence. |
| `python -m unittest tools.build.test_quartus_flow -v` | Covers exact output/selector contracts, native/WSL forwarding, write-free dry-run, include/MIF materialization, authenticated base/copy provenance, exact ten-record processing, assembler false-PASS gates, interrupted commands, staged-image substitution, stale-output/SOF rejection, reports/timing, and missing tools. |
| `python -m unittest tools.stats.test_ci_stats -v` | Pass/fail/planned counting, missing-required-input, output, and dry-run contracts pass. |
| `python tools/build/frog_builder.py -stats_collection -dry_run` | Configured report contract validates without reading inputs or writing output. |
| `python tools/build/frog_builder.py -stats_collection` | Writes JSON and Markdown statistics from the configured builder reports; missing required inputs fail actionably. |
| `python -m pip install -r tools/wiki_creator/requirements.txt` | Installs the pinned lightweight Markdown renderer used by the wiki target. |
| `python -m unittest tools.wiki_creator.test_wiki_creator -v` | Runs focused wiki-generator contract tests. |
| `python tools/build/frog_builder.py -wiki_generation -dry_run -json` | Wiki inputs, links, assets, navigation, rendering, and planned pages are reported without writing output. |
| `python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site` | Static wiki site is generated under ignored local output. |
| `python tools/build/frog_builder.py -list_targets` | Implemented and planned builder target families. |
| `python tools/build/frog_builder.py -ip frog_cpu -test mmio-basic -dry_run` | Prints the resolved software-image simulation action without executing it. |
| `python tools/build/frog_builder.py -ip frog_cpu -fpga program -test fpga-demo -dry_run -json` | Reports the planned safe-program builder mapping as JSON without touching Quartus or hardware. |
| `python -m unittest tools.build.test_frog_builder.FriendlyBuilderCliTests -v` | Covers simulation, regression, lint, software-image, FPGA aliases/program options, stats, execution, dry-run, help, JSON, and unsupported-form mappings. |
| `python tools/ci_check/host_check.py -tag local` | Table report; exit `0` when required-now tools are present. |
| `python tools/ci_check/host_check.py -tag ci -json` | Valid JSON with `ok`, `host`, and `tools`. |
| `python tools/ci_check/host_check.py -dry_run` | Planned-check listing; exit `0`; no probes run. |
| Missing a required-now tool | `RESULT: FAIL` with remediation; exit `1`. |

## Traceability

- Issue: 05 - Add host dependency and wrapper bootstrap checks.
- Issue: 06 - Introduce Python builder project bootstrap.
- Issue: 32 - Add builder-owned Quartus synthesis and full-compile targets.
- Issue: 33 - Add MIF reload and FPGA software-image selector flow.
- Issue: 134 - Add focused RV32I conformance descriptors, execution, and Level 2 selection.
- Implementation: `tools/build/frog_builder.py`, `tools/ci_check/host_check.py`,
  `tools/build/rv32i_conformance.py`, `cfg/bin/frog-build`, `cfg/bin/frog-build.cmd`, `.github/workflows/ci.yml`.
- Future: later issues extend `tools/build/` and the `frog-build` actions
  without bypassing the builder-owned flow.

## Issue #133 Structural Checker Contract

`-rtl_compile` runs `tools.ci_check.rtl_structure_check` before optional local
simulation and includes `{files, modules, packages, arrays, direct_exceptions,
diagnostics}` under `structure` in its JSON. It also performs static RAM geometry
checks for IMEM, DMEM, VGA text/font, and the register file. CI executes the
checker fixture unit tests and emits the JSON report as an ignored artifact
input. The action `-regfile_smoke` is the focused executable storage test; its
friendly selector is `regfile-structure-smoke`.

## Issue #134 RV32I Conformance Contract

`src/dv/rv_cpu/tests/rv32i_conformance/suite.json` is the suite registry.
Each focused `test.json` owns its schema, ID, source, category, tags, checks,
regression level, expected signature/trap count, timeout, and oracle. Compiler,
linker, harness, memory-region, and complete artifact-suffix defaults are
inherited once from the suite; aggregate regression entries own failure triage
and the next debug surface. Real execution
materializes ignored selector manifests, reuses the software-image/SoC
simulation pipeline, and removes its temporary in-memory registry entries after
each program. Dry-run validates the same descriptor and memory-map contracts but
does not materialize manifests. The friendly selector
`cpu-rv32i-conformance` maps to all three focused levels. Direct and friendly
regression forms accept `-software_toolchain native|wsl` and propagate the
chosen backend to every conformance and software-image-simulation child, so a
clean split Windows/WSL host does not depend on manually prebuilt images.


## Canonical Memory-Map Actions

| Command | Contract |
| --- | --- |
| `python tools/build/frog_builder.py -memory_map_check -json` | Read-only parse/schema/semantic validation plus deterministic drift check for RTL, C, and linker consumers; nonzero with YAML key, consumer, and regeneration remediation. |
| `python tools/build/frog_builder.py -memory_map_generate -json` | Regenerates only the declared `rv_pkg.sv` block, `memory_map.h`, and linker `MEMORY` block. |
| `python -m unittest tools.build.test_memory_map -v` | Positive/negative schema, determinism, propagation, write-free check, stale consumer, and manifest-binding fixtures. |

`-config_qa`, `-rtl_compile`, software-image dry runs/builds, UART image loading,
and Quartus planning/materialization use `tools.build.memory_map`. Hosted CI runs
the dedicated check before RTL. Generation is an intentional maintainer action;
check mode never writes or repairs stale output.
