# FROG Wiki Scaffold

Purpose: checked-in spec scaffold and implementation hint pack for the human-led `frog-bui` rebuild.

This directory is the project wiki/spec tree that the 50 issues will fill and refine. It is not a separate workshop meta-directory. Issues should update these files as code, tests, tools, CI, FPGA flow, and Pages mature.

Spec ownership, agile evolution rules, and the discipline map live in
`issues/overview.md`. Specs are intentionally skeletal at bootstrap and are
filled or validated by later ordered issues rather than being completed upfront.

Do not create `wiki/workshop/` in the clean-rebuild target.

## Top-Level Areas

| Area | Purpose |
| --- | --- |
| `src/rtl/` | RTL BKM, high-level architecture, MAS files, package/interface hints. |
| `src/dv/` | DV BKM, verification plan, UVM-like TB component specs, test/regression specs. |
| `src/sw/` | Software BKM, platform stack, startup/linker/runtime/device/display/input/program specs. |
| `src/fpga/` | FPGA BKM, DE10-Lite board, Quartus synthesis/full/reload/programming specs. |
| `tools/` | Tool BKM and PRD/spec files for human/AI-facing tools. |
| `devops/` | Builder, GitHub flow, CI/runner, review and artifact policy. |
| `issues/` | Issue outline, capabilities contract, and issue BKM. |
| `project/` | Product PRD, project BKM, system architecture, root layout. |

## Files

- `devops/BKM-gh.md`
- `devops/gh-ci-and-runner.md`
- `issues/50-issue-outline.md`
- `issues/BKM-issues.md`
- `issues/final-project-capabilities.md`
- `issues/overview.md`
- `issues/template.md`
- `project/BKM-project.md`
- `project/PRD.md`
- `project/root-layout.md`
- `project/system-architecture.md`
- `src/dv/BKM-dv.md`
- `src/dv/regression/levels.md`
- `src/dv/regression/reporting.md`
- `src/dv/regression/selection-policy.md`
- `src/dv/tb/BKM-tb.md`
- `src/dv/tb/agent.md`
- `src/dv/tb/bfm.md`
- `src/dv/tb/checkers.md`
- `src/dv/tb/configuration.md`
- `src/dv/tb/coverage.md`
- `src/dv/tb/driver.md`
- `src/dv/tb/env.md`
- `src/dv/tb/interfaces.md`
- `src/dv/tb/monitor.md`
- `src/dv/tb/reference-model.md`
- `src/dv/tb/retirement-tracker.md`
- `src/dv/tb/scoreboard.md`
- `src/dv/tb/sequences-and-tests.md`
- `src/dv/tb/trace-and-logging.md`
- `src/dv/tests/component-tests.md`
- `src/dv/tests/cpu-tests.md`
- `src/dv/tests/soc-integration-tests.md`
- `src/dv/tests/test-taxonomy.md`
- `src/dv/verification_plan.md`
- `src/fpga/BKM-fpga.md`
- `src/fpga/de10_lite/board.md`
- `src/fpga/de10_lite/clocks-and-reset.md`
- `src/fpga/de10_lite/pins.md`
- `src/fpga/de10_lite/programming.md`
- `src/fpga/quartus/full-compile.md`
- `src/fpga/quartus/mif-reload.md`
- `src/fpga/quartus/reports-and-artifacts.md`
- `src/fpga/quartus/synthesis.md`
- `src/rtl/BKM-RTL.md`
- `src/rtl/HAS.md`
- `src/rtl/MAS/MAS_cpu_control.md`
- `src/rtl/MAS/MAS_cpu_datapath.md`
- `src/rtl/MAS/MAS_memory_subsystem.md`
- `src/rtl/MAS/MAS_ps2.md`
- `src/rtl/MAS/MAS_rv_cpu.md`
- `src/rtl/MAS/MAS_rv_csr.md`
- `src/rtl/MAS/MAS_uart.md`
- `src/rtl/MAS/MAS_vga.md`
- `src/rtl/reference/README.md`
- `src/rtl/reference/module-interface-map.md`
- `src/rtl/reference/rv-pkg-reference.md`
- `src/rtl/reference/sequential-macros-reference.md`
- `src/rtl/reference/uart-ctrl-pkg-reference.md`
- `src/sw/BKM-sw.md`
- `src/sw/platform-stack/console-and-input.md`
- `src/sw/platform-stack/device-apis.md`
- `src/sw/platform-stack/display-libs.md`
- `src/sw/platform-stack/linker.md`
- `src/sw/platform-stack/program-integration.md`
- `src/sw/platform-stack/runtime.md`
- `src/sw/platform-stack/software-image-artifacts.md`
- `src/sw/platform-stack/startup.md`
- `src/sw/programs.md`
- `tools/BKM-tools.md`
- `tools/frog-build-sim/PRD.md`
- `tools/frog-build-sim/specs.md`
- `tools/uart-cli/PRD.md`
- `tools/uart-cli/specs.md`
- `tools/uart-gui/PRD.md`
- `tools/uart-gui/specs.md`
