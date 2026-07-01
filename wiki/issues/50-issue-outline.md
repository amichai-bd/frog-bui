# 50-Issue Workshop Outline

## TLDR

This page is the ordered roadmap for the FROG clean rebuild. GitHub issues are the source of truth for bodies, labels, milestones, and state; this file captures the sequence at bootstrap time.

Use this page when planning or executing issue-driven work. The main thing to notice is how it preserves traceability: scope, labels, validation, artifacts, review, and closure are treated as project evidence rather than chat-only memory.

Purpose: ordered roadmap for the FROG clean rebuild. GitHub issues are the
source of truth for bodies, labels, milestones, and state; this file captures the
sequence at bootstrap time.

## Milestones

| Milestone | Issues | Theme |
| --- | --- | --- |
| MS1-v0.1 | 01-10 | Repository bootstrap, wiki seed, builder bootstrap, first smoke paths. |
| MS2-v0.5 | 11-20 | CPU baseline, DV environment, software images, early statistics. |
| MS3-v0.8 | 21-30 | MMIO devices, UART/VGA/PS2, software platform, builder CLI hardening. |
| MS4-v0.9 | 31-40 | DE10-Lite FPGA flow, runner routing, Pages/wiki generation, reporting. |
| MS5-v1.0 | 41-50 | Drift audit, validation, polish, readiness review, final handoff. |

## Ordered Issues

| # | Title |
| --- | --- |
| 01 | Bootstrap repository layout and root agent contract |
| 02 | Define issue lifecycle, labels, and PR policy |
| 03 | Seed project wiki, BKMs, and spec ownership model |
| 04 | Seed repo-local agent skills and AGENTS.md skill policy |
| 05 | Add host dependency and wrapper bootstrap checks |
| 06 | Introduce Python builder project bootstrap |
| 07 | Define hosted and self-hosted runner responsibilities |
| 08 | Create product wiki landing and `wiki-creator.py` requirements |
| 09 | Add minimal RTL package, macros, and compile target |
| 10 | Add first DV/SW smoke path through the Python builder |
| 11 | Expand CPU HAS/MAS and package contracts |
| 12 | Implement CPU fetch/decode/execute datapath baseline |
| 13 | Implement control, branch, stall, and writeback policy |
| 14 | Add memory subsystem shell and MMIO address contract |
| 15 | Implement RV32I arithmetic, branch, load/store smoke coverage |
| 16 | Build lightweight TB environment components |
| 17 | Add RV32I reference model and retired comparison path |
| 18 | Define level0 and level1 CPU regression manifests |
| 19 | Add startup, linker, runtime, and software image artifacts |
| 20 | Publish simulation and regression statistics into CI artifacts |
| 21 | Implement MMIO device register contract and software APIs |
| 22 | Add UART/debug subsystem RTL and DV coverage |
| 23 | Implement UART CLI protocol and JSON/dry-run behavior |
| 24 | Add VGA text/font memory and display subsystem path |
| 25 | Build software platform libraries for display, input, and console |
| 26 | Add software demo programs for MMIO, VGA, UART, and console |
| 27 | Add PS2/input direction and integration tests |
| 28 | Add SoC integration tests driven by software images |
| 29 | Implement `frog-build` Python builder CLI for sim/regression/FPGA selectors |
| 30 | Harden level1 regression reporting and failure diagnostics |
| 31 | Add DE10-Lite board project, pins, clocks, and reset contracts |
| 32 | Add Quartus synthesis and full compile Python builder targets |
| 33 | Add MIF reload and FPGA software image selector flow |
| 34 | Add safe FPGA programming wrapper and artifact checks |
| 35 | Implement self-hosted runner documentation and CI routing |
| 36 | Implement GitHub Pages deployment for generated wiki |
| 37 | Implement `wiki-creator.py` markdown parsing and navigation |
| 38 | Add build, regression, synthesis, and wiki statistics data |
| 39 | Add level2 regression and CI gating policy |
| 40 | Add report retention, artifact publication, and integration handoff |
| 41 | Audit and close spec/source drift across all disciplines |
| 42 | Harden AGENTS.md, BKMs, and skills from implementation lessons |
| 43 | Audit detailed issue bodies and close planning gaps |
| 44 | Validate issue import/state workflow and workshop page |
| 45 | Polish wiki landing page, navigation, and spec presentation |
| 46 | Validate tool UX, error messages, JSON, and dry-run behavior |
| 47 | Validate FPGA demo, UART access, and board-visible behavior |
| 48 | Close regression, coverage, and reference-model confidence gaps |
| 49 | Run final clean-rebuild readiness review |
| 50 | Publish v1.0 workshop handoff and final status |
