# GitHub CI And Runner Specification

This page defines the technical CI and runner contract that implements `wiki/devops/BKM-gh.md`.

Use this page when deciding how GitHub, CI, runners, builder checks, branches, or PR evidence should behave. Focus on which work belongs on hosted runners, which work needs self-hosted resources, and what proof reviewers need.


## Overview

Hosted CI is the default for portable checks. The first hosted target is the
Python builder bootstrap:

```text
python3 tools/build/frog_builder.py -bootstrap -tag ci
```

The bootstrap target runs only Python-standard-library checks and checked-in
configuration validation, so it is suitable for GitHub-hosted runners.

## Scope

This spec covers CI workflow entrypoints, runner classes, and artifact handling.
It does not define the detailed behavior of every builder target; those
contracts live in `wiki/devops/python-builder.md` and later discipline specs.

## Runner Classes

| Label | Use |
| --- | --- |
| `runner:hosted` | Portable checks that need no local license, FPGA board, or vendor install. |
| `runner:self-hosted` | Questa, Quartus, FPGA programming, board access, or other local licensed flows. |
| `runner:none` | Documentation or policy-only changes with no runtime validation. |

Self-hosted flows must be selected because of a concrete tool, license, or
hardware requirement, not because a hosted check is inconvenient.

## Validation Ladder And Runner Responsibilities

The validation ladder in `AGENTS.md` groups checks into rungs from docs/spec
work up to board access. This matrix assigns each rung a runner class and a
gating level so hosted and self-hosted responsibilities never blur. It is the
runner responsibility matrix referenced by `wiki/devops/BKM-gh.md` and
`wiki/src/fpga/BKM-fpga.md`.

Gating levels:

- **required-pr**: must pass on every pull request and `main` push.
- **required-code**: required for PRs that touch the rung's discipline (RTL, DV,
  SW, or FPGA) once its builder target and a runner are available.
- **scheduled**: runs on a schedule (for example nightly) rather than per PR.
- **manual**: runs on `workflow_dispatch` or local invocation only.
- **hardware-licensed-only**: runs only where licensed tools, the simulator, or
  the board are present, never on hosted runners.

| Rung | Validation Ladder Stage | Runner Class | Gating Level | Notes |
| --- | --- | --- | --- | --- |
| Host check | Tools | `runner:hosted` | required-pr | `python tools/build/frog_builder.py -bootstrap -tag ci`; standard-library only. |
| Config QA | Tools | `runner:hosted` | required-pr | Validates checked-in `cfg/` inputs; no vendor tools. |
| Software image | SW | `runner:hosted` | required-code | Installs the open bare-metal RISC-V GCC/binutils packages, runs focused builder/host and conformance-descriptor tests, and builds `c-smoke` plus the registered Issue #26 demos; generated images are not uploaded or committed. |
| Wiki generation and validation | Docs/spec | `runner:hosted` | required-pr | Installs the pinned lightweight Markdown dependency, runs generator unit tests, validates links/assets/navigation, and builds the Pages artifact. |
| RTL compile | RTL | `runner:self-hosted` | required-code, hardware-licensed-only | Package/module compile or lint via licensed simulator; scheduled/manual until a runner is registered. |
| DV compile | DV | `runner:self-hosted` | required-code, hardware-licensed-only | Testbench elaboration via licensed simulator. |
| Smoke test | DV | `runner:self-hosted` | required-code, hardware-licensed-only | Fast functional gate for RTL/DV/SW PRs. |
| Level0 regression | DV | `runner:self-hosted` | required-code, hardware-licensed-only | Per-PR regression once the simulator runner exists. |
| Level1 regression | DV | `runner:self-hosted` | scheduled, hardware-licensed-only | Broader nightly/pre-merge regression. |
| Level2 regression | DV | `runner:self-hosted` | scheduled/manual, hardware-licensed-only | Cumulative RV32I fence/alignment policy regression; it may also run before merge on request and is not a required live gate until a simulator runner is registered and its runtime is measured reliably. |
| CI statistics | Tools | `runner:hosted` | required-pr | Normalizes available builder reports; hosted regression inputs remain dry-run contracts. |
| Quartus synthesis | FPGA | `runner:self-hosted` | manual, hardware-licensed-only | `-quartus_synth -selector <image>` materializes the project, runs `quartus_map`, and retains the map report plus normalized evidence. |
| Full FPGA compile | FPGA | `runner:self-hosted` | manual, hardware-licensed-only | `-quartus_full_compile -selector <image>` runs the complete flow and retains map/fit/timing/flow reports plus the SOF. |
| MIF reload | FPGA | `runner:self-hosted` | manual, hardware-licensed-only | `-mif_reload -selector <target> -base_selector <base>` validates the explicit compatible base, runs `quartus_cdb --update_mif` plus `quartus_asm`, and retains target/base/MIF/SOF evidence; no board required. |
| Safe programming | FPGA | `runner:self-hosted` | manual, hardware-licensed-only | `-safe_program -selector <image>` authenticates a builder-owned SOF, selects one USB-Blaster, and requires strict Quartus success proof. |
| Board/UART validation | FPGA | `runner:self-hosted` | manual, hardware-licensed-only | Requires physical board and UART access. |

Rules that follow from this matrix:

- Hosted rungs (host check, config QA, wiki/spec link check) are the only checks
  required for normal pull requests, so a PR that touches no licensed/hardware
  discipline never depends on a `runner:self-hosted` label.
- Every rung that needs the simulator, Quartus, or the board is
  `runner:self-hosted`. Hosted workflow definitions must not request a
  self-hosted runner for portable work, and Pages and statistics publication
  must not depend on any local hardware rung.
- Self-hosted rungs may run as `required-code`, `scheduled`, or `manual`, but
  they remain `hardware-licensed-only` and are gated behind a registered
  runner; until one exists they are documented as manual/scheduled rather than
  blocking hosted PRs.
- Quartus dry-runs are portable, write-free contract validation and may run on a
  hosted machine, but their result remains `planned`. Only a real self-hosted
  report with the required vendor outputs may claim synthesis, full-compile, or
  reload success.
- A Windows self-hosted Quartus runner may explicitly select
  `-software_toolchain wsl`. Only the RISC-V GCC/binutils image build crosses
  into the default WSL distribution; native Windows Quartus consumes the
  generated MIFs after the builder verifies the successful manifest and hashes.
  Missing tools, a failed WSL build, missing/hash-mismatched artifacts, or
  Quartus/report/timing failures remain hard failures.

Hosted CI validates the RTL structural checker and `cfg/ci/dv_regressions.json` through bootstrap config QA
and dry-runs all three expanded levels on every PR.
Level0 includes the builder-owned PS2 component smoke alongside UART, MMIO,
VGA, CPU simulation, and six focused base RV32I conformance programs. Hosted
jobs validate its exact command/markers as a
planned contract; only a self-hosted/local ModelSim or Questa run may report it
as executed pass/fail evidence.
Level1 includes executable `cpu-software-image-contract`, `mmio-basic-soc-software`,
`illegal-trap-runtime-soc-software`, `vga-pixel-soc-software`, and
`console-demo-soc-software` labels. Normal self-hosted actions require the
bare-metal RISC-V compiler and ModelSim/Questa. Hash-verifying `-prebuilt` is
available for a split WSL-build/Windows-simulation host; it is never a hosted
PASS substitute and validates current selector/source/header/linker/map inputs
and every artifact first.
The stable `cpu-software-image-contract` label runs the `c-smoke` target
self-check rather than contract-only validation. Level1 additionally executes
three hazards, wrong-path, and illegal/reserved
conformance programs. Level2 adds the FENCE/FENCE.I and precise
instruction/load/store alignment policy programs.
The manifest maps the level0 suite to the `required-code` self-hosted rung and
level1/level2 to nightly, pre-merge-on-request, or manual self-hosted execution.
CI and agents invoke all three through
`python tools/build/frog_builder.py -regression -level <level>` and may retain
`workdir/regression/<level>/*.log` as failure or review artifacts. Manifest runner
values are CI-scheduling metadata: the local builder reports them but does not
verify runner identity. Real simulator-backed actions require a self-hosted or
local environment with ModelSim or Questa available; hosted jobs execute only
manifest dry-runs.

Level 2 is not a required live merge gate while no simulator runner is
registered. Real execution is manual, scheduled, or requested before merge.
Runner registration and measured reliable runtime are prerequisites before
Level 2 can become a required live check.

Executed regressions also produce stable `summary.json` and `summary.md` files
under `workdir/regression/<level>/`. The hosted workflow always uploads its
level0/level1/level2 dry-run contract JSON in
`regression-diagnostics-<run-id>` for 14 days; the upload also includes
generated summaries and per-test logs when present in the job workspace. A
future self-hosted regression job must preserve this artifact contract. The
structured failure contract is defined in
`wiki/src/dv/regression/report-format.md`.

## Interfaces And Artifacts

| Path or signal | Role |
| --- | --- |
| `.github/workflows/ci.yml` | Hosted bootstrap workflow. |
| `cfg/ci/` | Checked-in CI helper inputs and future selector files. |
| `tools/build/frog_builder.py` | Builder entrypoint used by CI. |
| `tools/ci_check/` | Bootstrap and policy checks called by the builder. |
| `workdir/` | Ignored local generated output root. |
| CI artifacts | Retained logs/reports when a workflow needs reviewer-visible output. |
| `cfg/ci/stats_collection.json` | Statistics input, runner, mode, retention, and triage contract. |
| `workdir/reports/ci-stats/` | Generated `ci-stats.json` and `ci-stats.md` staging directory. |
| `workdir/regression/<level>/summary.{json,md}` | Stable executed-regression result and first-failure diagnostics. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/materialization.json` | Hash-traceable generated Quartus project and selected-MIF record. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/reports/` | Normalized JSON/Markdown/log evidence retained with vendor reports when a self-hosted flow runs. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/quartus_full_compile/project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.sof` | Builder-declared base full-compile SOF. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/mif_reload/project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.sof` | Builder-declared refreshed SOF and adjacent assembler report; safe programming authenticates this provenance explicitly. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/safe_program/authenticated/frog_cpu_de10_lite.sof` | Ephemeral exact-hash snapshot passed to `quartus_pgm` under the selector programming lock; not a source of truth. |
| `workdir/fpga/rv_cpu/de10_lite/<selector>/safe_program/reports/` | Normalized programming JSON/Markdown/log evidence; it records source/snapshot provenance, cable discovery, command proof, and a separate UART status. |

Generated logs, MIFs, SOFs, simulator databases, Quartus output directories, and
builder scratch files are not source. CI may retain them as artifacts when they
help review a failure or result.

## Early Statistics Job Contract

| Statistics label | Builder command | Owning runner / requirement | Expected report or log |
| --- | --- | --- | --- |
| `hosted-bootstrap` | `python tools/build/frog_builder.py -bootstrap -tag ci -json` | hosted / required | `workdir/reports/ci-input/bootstrap.json` |
| `rtl-structure` | `python tools/build/frog_builder.py -rtl_compile -dry_run -json` plus checker fixtures | hosted / required | `workdir/reports/ci-input/rtl-structure.json` |
| `cpu-level0-regression-contract` | `python tools/build/frog_builder.py -regression -level level0 -dry_run -json` | self-hosted simulation, produced as hosted dry-run / required contract | input JSON; real logs at `workdir/regression/level0/*.log` |
| `cpu-level1-regression-contract` | `python tools/build/frog_builder.py -regression -level level1 -dry_run -json` | self-hosted simulation, produced as hosted dry-run / required contract | input JSON; real logs at `workdir/regression/level1/*.log` |
| `cpu-level2-regression-contract` | `python tools/build/frog_builder.py -regression -level level2 -dry_run -json` | self-hosted simulation, produced as hosted dry-run / required contract | input JSON; real logs at `workdir/regression/level2/*.log` |
| `c-smoke-software-image` | `python tools/build/frog_builder.py -software_image -selector c-smoke -json` | hosted / required | input JSON and `workdir/build/software_images/c-smoke/` |
| `wiki-generation` | `python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site -json` | hosted / required | input JSON and generated wiki tree |

The workflow job is `bootstrap`. Its final `Collect CI statistics` step writes
the two files uploaded as `ci-stats-<run-id>`. Exact input paths and actionable
failure-triage notes are configuration-owned in
`cfg/ci/stats_collection.json`, so this table and the collector cannot silently
assign different runner or log contracts.

## Behavior

- PR and `main` push workflows run hosted bootstrap checks.
- GitHub Pages publishing, statistics reporting, wiki/spec link checks, policy
  checks, and common CI run on `runner:hosted` and must not depend on a local
  simulator, Quartus install, or board.
- The Pages site is generated from the checked-in `wiki/` tree by the
  builder-owned wiki generator. Generated Pages HTML is published as a hosted CI
  artifact from `workdir/wiki_site` and is not a checked-in `docs/` source tree.
  The generator requirements live in `wiki/tools/wiki-creator/PRD.md` and
  `wiki/tools/wiki-creator/specs.md`.
- The Pages workflow runs on every `main` push so every merge refreshes the
  generated public wiki. Pull request CI also builds the generated site locally
  as a hosted check before merge.
- Pull-request CI and Pages install `tools/wiki_creator/requirements.txt` before
  invoking the builder. Pull-request CI also runs
  `python -m unittest tools.wiki_creator.test_execution_atlas tools.wiki_creator.test_wiki_creator -v`,
  including the hosted-safe client-side atlas file-renderer regression.
- Successful CI runs upload the generated `workdir/wiki_site` tree as a
  `wiki-site-<run-id>` review artifact retained for seven days. This provides a
  downloadable PR preview without committing generated output.
- Every hosted run attempts statistics collection with `if: always()` and
  uploads `ci-stats-<run-id>` for 14 days. The artifact contains JSON and
  Markdown summaries with compile/test/regression counts, runner ownership,
  report/log paths, and failure-triage notes. Missing required inputs are
  reported as failures rather than silently omitted.
- Level0/Level1/Level2 entries produced on hosted CI use `dry-run-contract` mode and
  retain nested test status `planned`. Only a self-hosted/local report from a
  real simulator run may describe those tests as executed passes or failures.
- Hosted checks must fail with deterministic command output and actionable
  remediation.
- Hosted UART validation runs both the CLI and FPGA Control Center suites. GUI
  tests inject serial, terminal, and builder seams; they do not open hardware or
  relabel a physical operation as passing.
- Hosted CI explicitly installs Node.js 22 and runs
  `node tools/uart_ctrl/test_gui_keyboard.cjs` before the UART suites.
  This executes the shipped frontend keyboard handlers with DOM/HTTP boundary
  fakes, covering layouts, game bindings, activation and held-key release.
  Missing Node fails that CI step; the optional local Python-suite skip cannot
  silently remove this regression from CI. Real browser/FPGA evidence is
  documented separately in the [input audit](../tools/uart-gui/input-regression-audit.md).
- Hosted software-image validation really builds `c-smoke`, `mmio-basic`,
  `vga-pixel-smoke`, `console-demo`, `fpga-demo`, `snake-game`, `dino-game`,
  and `tic-tac-toe`. Hosted validation alone
  does not claim CPU execution. The five finite self-hosted level1 selectors
  named above are executable SoC evidence; `fpga-demo` remains independently
  build/board-facing and does not claim board execution.
- Required-later tools may be reported as optional in hosted bootstrap checks.
- Licensed simulator, FPGA, programming, and board checks belong on
  `runner:self-hosted` once their builder targets exist.
- Direct Quartus dry-runs validate board sources, selected software-image inputs,
  generated paths, command shape, and required artifacts without writing output.
  Real actions fail clearly when the licensed executable is absent and never
  fall back to a hosted success.
- CI steps call repo-local builder wrappers or `tools/build/frog_builder.py`;
  they do not call vendor tools directly.

## Validation

| Command | Expected |
| --- | --- |
| `python tools/build/frog_builder.py -bootstrap -tag ci` | Hosted-safe bootstrap succeeds with required-now tools. |
| `python tools/build/frog_builder.py -bootstrap -tag ci -json` | JSON includes target, steps, host, and ok fields. |
| `python -m unittest tools.wiki_creator.test_execution_atlas tools.wiki_creator.test_wiki_creator -v` | Generator discovery, navigation, atlas client-side source fidelity, rendering, asset, and failure-mode contracts pass. |
| `python -m unittest tools.build.test_rv32i_conformance -v` | All eleven focused descriptors, level membership, inherited defaults, and builder dry-run expansion pass on hosted Python. |
| `python tools/build/frog_builder.py -regression -level level2 -dry_run -json` | Hosted-safe cumulative Level 2 selection is valid and every nested test remains `planned`. |
| `python tools/build/frog_builder.py -quartus_synth -selector c-smoke -dry_run -json` | Hosted-safe contract result is `planned`; no project or artifact is written. |
| `python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo -dry_run -json` | Hosted-safe full-flow plan names every required report and SOF without running Quartus. |
| `python tools/build/frog_builder.py -mif_reload -selector snake-game -base_selector frog-welcome -dry_run -json` | Hosted-safe reload plan names the explicit base and target, both commands, assembler report, and SOF; status remains planned. |
| `python -m unittest tools.uart_ctrl.test_uart_ctrl tools.uart_ctrl.test_uart_gui -v` | UART CLI and GUI controller/API/static-asset behavior pass with hosted fake transports and no board. |
| `python tools/build/frog_builder.py -wiki_generation -dry_run -json` | Approved inputs, internal links/assets, navigation, rendering, and output IDs validate without writing output. |
| `python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site` | Hosted-safe generated wiki artifact is written under ignored `workdir/`. |
| `python tools/build/frog_builder.py -list_targets` | Lists implemented hosted targets and planned later targets. |
| `python tools/build/frog_builder.py -stats_collection -dry_run` | Validates the statistics artifact contract without report inputs or output. |
| `python tools/build/frog_builder.py -stats_collection` | Produces the JSON/Markdown CI statistics staging artifact. |
