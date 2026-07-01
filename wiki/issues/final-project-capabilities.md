# Final Project Capabilities

## TLDR

This page is the end-state capability contract for the FROG clean rebuild. Workshop issues and milestones decompose from this file.

Use this page when planning or executing issue-driven work. The main thing to notice is how it preserves traceability: scope, labels, validation, artifacts, review, and closure are treated as project evidence rather than chat-only memory.

Purpose: end-state capability contract for the FROG clean rebuild. Workshop
issues and milestones decompose from this file.

## Rebuild Outcome

A future agent or human should be able to recreate FROG by following the 50
GitHub issues, the `wiki/` specs, and the implementation under `src/`, `tools/`,
and `cfg/`.

## Capability Areas

| Area | Final Capability |
| --- | --- |
| Specs and wiki | Living product specs under `wiki/` with BKMs, MAS/HAS contracts, tool PRDs, and generated Pages/wiki navigation. |
| RTL | RV32I CPU, memory subsystem, UART/debug, VGA, and PS2/input integrated for DE10-Lite. |
| DV | Lightweight UVM-style environments, RV32I reference model, regressions, and actionable reporting. |
| Software | Startup, linker, runtime, device APIs, display/input/console libraries, and demo programs. |
| Builder | Python `frog-build` CLI for simulation, regression, FPGA selectors, and statistics. |
| FPGA | DE10-Lite board project with synthesis, full compile, MIF reload, and safe programming wrappers. |
| DevOps | Hosted CI, optional self-hosted runner guidance, PR policy, artifact retention, and statistics publication. |
| Agent workflow | `AGENTS.md`, repo-local skills, focused branches, and issue-driven handoffs. |

## Non-Goals At Bootstrap

The bootstrap milestone does not require working RTL, DV, software, FPGA flows,
or full CI. Those arrive through later ordered issues.

## Acceptance Lens

The rebuild is complete when issue 50 closes with:

- Spec/source alignment audited across disciplines
- Tool UX validated for CLI, JSON, and dry-run behavior
- FPGA demo behavior validated on DE10-Lite
- Regression and reference-model confidence gaps closed
- Final readiness review and v1.0 handoff published
