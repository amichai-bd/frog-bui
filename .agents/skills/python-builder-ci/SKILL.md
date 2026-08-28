---
name: python-builder-ci
description: >-
  Bootstrap and extend the Python builder, CI checks, and validation wrappers.
  Use when an issue touches tools/build, tools/ci_check, cfg/ci, or hosted CI
  bootstrap behavior.
---

# Python Builder And CI

## When To Use

- An issue introduces or extends the Python builder project.
- CI needs bootstrap checks, policy validation, or artifact publication hooks.
- A new command must be callable by agents with stable CLI behavior.

## Governing BKMs And Specs

Read before editing covered paths (`tools/build/`, `tools/ci_check/`, `cfg/ci/`,
`.github/workflows/`):

- `wiki/devops/BKM-gh.md` — CI, runner, PR, and closure policy.
- `wiki/devops/gh-ci-and-runner.md` — hosted/self-hosted CI technical contract.
- `wiki/tools/BKM-tools.md` — tool philosophy and CLI/UX expectations.

## Rules

1. Keep the CLI as the primary automation contract.
2. Put builder implementation under `tools/build/` and policy checks under
   `tools/ci_check/`.
3. Do normal issue edits from the dedicated Codex worktree under `worktrees/`
   described by `AGENTS.md` and `wiki/devops/BKM-gh.md`.
4. Read configuration from `cfg/` instead of hard-coding host-specific paths.
5. Expose clear errors, exit codes, and optional JSON output for agents.
6. Route Quartus synthesis, full compile, MIF reload, programming, and
   statistics through builder-owned flows rather than standalone vendor
   entrypoints.
7. Keep `cfg/bin/frog-build` and `cfg/bin/frog-build.cmd` as thin wrappers
   around `tools/build/frog_builder.py`.
8. Seed new builder targets in the target taxonomy before implementing a full
    backend, and classify runner needs as hosted or self-hosted.
9. Drive CPU regression selection from `cfg/ci/dv_regressions.json`; preserve
   stable level and test labels, enforce timeouts and required log markers, and
   write generated logs below the manifest-owned output root under `workdir/`.
   Fail-fast is fixed behavior; overall budgets and runner names are policy
   metadata. Publish normalized summary fields through the Issue #20 statistics
   contract instead of duplicating them in the regression manifest.
10. Publish normalized builder/regression evidence through
    `-stats_collection`, using `cfg/ci/stats_collection.json`. Keep real
    simulator results distinct from hosted dry-run contracts, retain report
    and log paths for triage, and stage JSON/Markdown below
    `workdir/reports/ci-stats/` for CI upload.
11. Treat `-vga_smoke` as the narrow display simulation action and keep its
    descriptor, level0 manifest entry, timeout, and summary markers aligned.
    Software-image generation publishes `imem`, `dmem`, `vga_text`, and
    `vga_font` memory outputs from one selector build.
12. Keep the registered Issue #26 software selectors visible to `-software_image`;
    validate every manifest input during dry-run and really build `c-smoke`,
    `mmio-basic`, `vga-pixel-smoke`, `console-demo`, and `fpga-demo` in hosted
    CI. DV/SW contract reports must not be described as CPU or FPGA execution.
13. Keep `-ps2_smoke`, its serialized-frame descriptor/testbench, the stable
    `ps2-keyboard-smoke` level0 entry, 120-second timeout, and PS2 summary/PASS
    markers aligned. Help must not execute simulation, unknown flags are usage
    errors, and hosted dry-run is planned contract evidence only.
14. Keep `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, and
    `console-demo` executable through `-software_image_sim` on a self-hosted
    compiler/simulator environment with stable level1 labels. The normal path
    rebuilds; both fresh and `-prebuilt` paths must verify the generated
    manifest, selector/source inputs, public software headers, linker script,
    canonical memory map, and artifact hashes. Contract-only and dry-run results
    must remain distinguishable from simulator passes and execution counts.
15. Keep `cfg/bin/frog-build` and `.cmd` thin. Friendly `-ip` forms are parsed
    by `frog_builder.py`, resolve only to builder-owned actions, print without
    execution in dry-run, and reject unsupported combinations with exit code 2.
16. Executed regressions write stable `summary.json` and `summary.md` beside
    per-test logs. Preserve exact command, selector/software image, optional
    seed/config, reason, artifacts, and configuration-owned next-debug guidance;
    dry-run must remain write-free and CI artifacts must retain report pointers.
17. Keep `-quartus_synth` and `-quartus_full_compile` implemented only through
    `tools/build/`. They validate the board manifest and selected software image,
    materialize a self-contained generated project, run `quartus_map` or
    `quartus_sh --flow compile`, and fail when required reports/SOFs are absent.
18. Quartus dry-run succeeds without licensed tools and writes nothing. Real
    actions require `runner:self-hosted`, write normalized JSON/Markdown/log
    evidence under `workdir/fpga/`, and return an actionable failure when the
    required Quartus executable is missing. Direct action help is side-effect
    free and unknown/malformed flags are usage errors.
19. Before a real Quartus attempt, invalidate prior output for that exact
    selector/flow. Full compile must reject machine-detectable timing failure
    evidence even when Quartus returns zero and all expected files exist.
    Hosted CI validates focused tests, config, and both direct dry-run contracts;
    it must not relabel a planned flow as executed.
20. Keep the software-image backend explicit: native is the default and
    `-software_toolchain wsl` selects the default WSL distribution on Windows.
    Translate repository-local paths only, record backend provenance, and
    require a complete GCC/binutils build plus the existing generated-manifest
    and MIF hash checks before native Quartus starts. Do not add prebuilt or
    partial-output fallback behavior to Issue #32 flows.
21. Issue #32 synthesis/full-compile actions enforce their timeouts on the
    complete native Quartus process tree and, when selected, the WSL software
    tool process group. Those timed-out descendants must not survive to create
    late artifacts after the FPGA action returns failure. Simulator/regression
    timeout ownership remains with its existing builder contracts.
22. Keep `-mif_reload` builder-owned and explicit-base fail-closed. Default the
    fitted base to the target selector, but permit a caller to name another
    registered selector whose complete full-compile project/database and every
    required artifact are authenticated against the current structural design.
    independently recheck current timing/RAM reports, and recheck the isolated
    copy before staging. Bind staged MIFs to the generated-image manifest, require
    exactly ten unique affirmative Quartus processed-MIF records, delete copied
    assembler/SOF evidence before execution, and require a fresh zero-error
    assembler report plus a nontruncated SOF. Missing-MIF diagnostics or an
    unchanged SOF when the payload changed are failures.
23. Keep `-safe_program` builder-owned and fail-closed. Accept only the exact
    current target full-compile or target reload SOF whose recorded fitted-base report,
    materialization, required outputs, and hashes remain valid. Program only an
    exact-hash private snapshot under an exclusive selector lock. Accept no arbitrary SOF path, reject ambiguous or absent
    USB-Blaster discovery, reject zero-exit runs without affirmative 100%
    configuration proof, and invalidate stale PASS evidence before real
    execution. Direct dry-run is write-free and UART ping remains a separate
    hardware acceptance result.

## CI Expectations

- Hosted GitHub Actions remain the default for normal checks.
- Self-hosted runners are reserved for licensed, hardware, or board flows.
- Failing checks must point to the broken command or policy.
- The hosted bootstrap command is
  `python tools/build/frog_builder.py -bootstrap -tag ci`.
- Hosted software-image validation compiles all registered Issue #26 selectors
  with the bare-metal RISC-V toolchain; generated images remain uncommitted.
- Builder-owned generated output belongs under ignored `workdir/` locations or
  CI artifacts, not source control.
- Hosted CI validates regression manifests through bootstrap config QA and
  level0/level1 dry-runs. Real CPU simulation runs only on registered
  self-hosted simulator runners according to `wiki/devops/gh-ci-and-runner.md`.
- Hosted CI uploads `ci-stats-<run-id>` for 14 days. Statistics collection uses
  failure-preserving workflow steps and must not relabel planned simulator
  tests, required skips, or missing expected outputs as executed passes.

## Conflict Handling

If this skill, the governing BKMs, and the issue disagree, update them together
in the same PR or record the conflict as a blocker on the issue.

## Output Expectations

- Tool or CI behavior changes update the relevant `wiki/devops/` or
  `wiki/tools/` specs in the same PR.


## Canonical Memory-Map Rule

Use `tools.build.memory_map` for every memory-map consumer. Keep
`-memory_map_check` read-only and hosted; keep `-memory_map_generate`
deterministic and limited to declared RTL/C/linker boundaries. Config QA, RTL
compile, software-image paths, and CI must fail on invalid schema or drift.
