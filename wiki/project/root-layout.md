# Root Repository Layout

This page is the canonical top-level directory contract for the FROG clean rebuild. Later issues must reuse these paths instead of inventing alternate names.

Use this page to understand the project-wide contract before diving into a discipline-specific file. Focus on how it keeps structure, goals, source ownership, and generated-output policy aligned across the rebuild.


## Top-Level Areas

| Path | Role |
| --- | --- |
| `AGENTS.md` | Root agent contract: mission, workflow, layout reference, generated-output policy. |
| `.agents/` | Repo-local agent skills and future agent policy files. |
| `cfg/` | Checked-in configuration, wrappers, and CI helper inputs. |
| `src/` | RTL, DV, software, and FPGA implementation source. |
| `tools/` | Human/AI-facing tool entrypoints and helper scripts. |
| `wiki/` | Product spec/wiki source tree (not a separate workshop meta-directory). |
| `workdir/` | Local scratch and generated working output (ignored, not source). |
| `worktrees/` | Ignored disposable Codex task worktrees, one child checkout per issue or one-off task. |

## Configuration (`cfg/`)

| Path | Role |
| --- | --- |
| `cfg/bin/` | Repo-local wrapper scripts and host-tool entrypoints. |
| `cfg/ci/` | CI helper inputs and hosted-check configuration. |
| `cfg/schema/` | Versioned machine-readable configuration schemas, including `memory_map.schema.json`. |
| `cfg/ip.yaml` | IP and toolchain path configuration placeholder. |
| `cfg/memory_map.yaml` | Enforceable canonical cross-layer memory-map contract. |

## Implementation Source (`src/`)

| Path | Role |
| --- | --- |
| `src/rtl/common/` | Shared RTL packages, macros, and utilities. |
| `src/rtl/rv_cpu/` | CPU RTL. |
| `src/rtl/uart_ctrl/` | UART host/control RTL. |
| `src/rtl/ps2_keyboard/` | PS2/input RTL. |
| `src/dv/rv_cpu/` | CPU verification environments and tests. |
| `src/dv/uart_ctrl/` | UART host/control verification. |
| `src/dv/ps2_keyboard/` | PS2/input verification. |
| `src/sw/include/frog/` | Public software headers. |
| `src/sw/runtime/` | Runtime and startup support code. |
| `src/sw/assets/` | Software image assets such as fonts and blobs. |
| `src/fpga/rv_cpu/de10_lite/` | DE10-Lite board project sources. |

## Tools (`tools/`)

| Path | Role |
| --- | --- |
| `tools/build/` | Python builder project and CLI implementation. |
| `tools/ci_check/` | Bootstrap and policy checks used by CI. |
| `tools/uart_ctrl/` | UART CLI/GUI tool implementation. |
| `tools/wiki_creator/` | Wiki generation tool implementation. |
| `tools/fpga/` | FPGA wrapper helpers owned by the builder flow. |
| `tools/stats/` | Statistics collection and reporting helpers. |

Quartus synthesis, full compile, MIF reload, programming, and statistics are
builder-owned flows. Do not create standalone Quartus-named user-entrypoint tool
families for synth, program, or stats.

## Product Wiki (`wiki/`)

| Path | Role |
| --- | --- |
| `wiki/cfg/` | Canonical configuration schema/workflow documentation. |
| `wiki/project/` | PRD, project BKM, architecture, and root layout. |
| `wiki/presentations/` | Diffable HTML/CSS presentations and their Wiki hub. |
| `wiki/devops/` | GitHub, CI, builder, and runner specs. |
| `wiki/issues/` | Issue outline, capabilities contract, and issue BKM. |
| `wiki/src/rtl/` | RTL BKM, HAS, MAS methodology, MAS files, and module ledger. |
| `wiki/src/rtl/MAS/` | RTL module architecture specs. |
| `wiki/src/dv/` | DV BKM, verification plan, and testbench methodology. |
| `wiki/src/sw/` | Software platform BKM, seeded software-image specs, and program contracts. |
| `wiki/src/fpga/` | FPGA and board-flow BKM; add concrete leaf specs only when needed. |
| `wiki/tools/` | Tool PRD/spec files. |

Do not create `wiki/workshop/` in the clean-rebuild target. Workshop planning
content lives in GitHub issues and the `wiki/issues/` product files.

## Generated And Ignored Output

The following are not source and must stay out of version control unless a later
issue explicitly changes policy:

- `workdir/`
- `worktrees/`
- Python builder caches and local package/build output
- Simulator logs and waveform databases
- Generated MIF/SOF/report artifacts
- Quartus local databases and `output_files/`

See `.gitignore` and `AGENTS.md` for the ignore policy.


## Canonical Configuration Documentation

`wiki/cfg/memory-map.md` owns the memory-map schema/generation workflow.
Generated consumers remain checked-in source at their canonical RTL/SW paths;
only build outputs belong under ignored `workdir/`. FPGA reload uses the builder
model and generated manifest rather than adding a parallel config tree.
