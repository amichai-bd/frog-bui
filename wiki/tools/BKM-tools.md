# Tools

This page introduces the philosophy and implementation style for tools created or documented by the FROG workshop.

Use this page when implementing or reviewing project tools. Focus on the CLI-first contract: stable flags, help, JSON where useful, dry-run behavior, predictable exits, and actionable errors.


## Philosophy

FROG tools should be simple, clear, predictable, and easy for AI agents and
humans to run. The primary control surface should be command-line behavior that
is stable enough for agents to call repeatedly during long debug loops.

GUI tools may exist, but they should not be the only way to perform core
project work. The CLI is the automation contract.

## CLI First

| Rule | Expected Implementation |
| --- | --- |
| Stable commands | Commands should keep predictable flags, output shape, and exit status. |
| Clear errors | Failures should explain what went wrong, what input caused it, and what to try next. |
| Agent-readable output | Prefer concise text for humans and JSON modes for automation when useful. |
| Dry-run support | Destructive, hardware-touching, or expensive operations should expose dry-run behavior where practical. |
| No hidden vendor calls | Tools should go through repo-local wrappers and configuration, not ad hoc vendor binary invocations. |

## Generic Tool UX Contract

Every FROG tool and builder wrapper (`frog-build`,
`frog-uart-ctrl`, `wiki-creator`, stats, and the Quartus/FPGA helpers) follows
this contract so agents can call them in long loops:

| Requirement | Expected Behavior |
| --- | --- |
| Help | A help flag (`-h`/`--help`) prints usage, actions, and flags. |
| Structured output | Expose `-json`/`--json` where structured output is useful for agents. |
| Dry-run | Expose `-dry_run`/`--dry-run` for expensive, hardware-touching, or destructive flows; it must perform no side effects. |
| Stable exit codes | `0` success, nonzero for failure (`1` operational failure, `2` usage error); keep codes stable across releases. |
| Deterministic errors | Same bad input yields the same actionable message every time. |
| No hidden required state | Behavior depends on explicit flags and checked-in `cfg/`, not undocumented environment or local-only state. |
| No direct vendor calls | Normal agent workflow goes through repo-local wrappers, never ad hoc Quartus/Questa/GCC binary invocations. |

The builder bootstrap (`frog-build -bootstrap -tag <tag>`) and host check
(`frog-build -host_check -tag <tag>`) are the first tool flows to implement
this contract; their full behavior is specified in
`wiki/devops/python-builder.md`.

## Tool Specs

Each tool directory has:

| File | Role |
| --- | --- |
| `PRD.md` | User-facing purpose, workflows, users, goals, non-goals, and acceptance criteria. |
| `specs.md` | Technical interface, flags, inputs, outputs, errors, artifacts, and validation. |

This split lets issues evolve user intent and technical behavior independently
while keeping both under version control.

## Error And Recovery Style

Errors should be actionable for long-running agents. A good error message tells
the agent:

| Error Detail | Example Intent |
| --- | --- |
| What failed | Missing tool, invalid flag, missing artifact, failed build label, unavailable UART port. |
| Where it failed | Path, builder target, config file, serial port, or generated artifact. |
| Why it failed | Unsupported selector, stale build output, missing dependency, invalid state. |
| How to recover | Build the required target, pass a supported flag, rerun with dry-run, or inspect a named log. |

Builder compile/sim text output should also:

| Detail | Expected Behavior |
| --- | --- |
| Human-first summary | Lead with what happened, explicit state, target/selector, hardware touch, selected artifact, next action, and current detailed evidence. Put implementation detail after it. |
| Colored RESULT | Print `PASS` in green, `FAIL` in red, and `PLANNED` in yellow when stdout is a TTY (`NO_COLOR` disables; `FORCE_COLOR` forces). Keep `NOT_RUN`, `NOT_CHECKED`, and `NOT_APPLICABLE` distinct. |
| Actionable log link | On simulator/compile/regression runs, print the repository-relative stable `*_latest.log` only when the current report also owns its stamped peer. Never print an unproven prior-run path; dry-run prints none. |
| Short error summary | Prefer extracted `vlog`/`vsim` error lines or missing marker reasons in the terminal; keep the full transcript in the log. |
| Regression scannability | List each selected test with PASS/FAIL; expand details only for failures. |
| Regression diagnostics | Preserve stable JSON/Markdown summaries, exact command and log pointers, selector/image/config context, and the likely next debug surface. |
| Machine compatibility | Treat `-json` and versioned report schemas as canonical automation contracts; audit all consumers before any shape or semantic change. |

## Expected Tool Behaviors

| Tool | BKM Direction |
| --- | --- |
| `frog-build` | Human-friendly frontend and direct builder wrapper that maps supported simulation, regression, lint, FPGA, and stats forms to builder-owned actions and fails clearly for unsupported forms. |
| `uart-cli` | Scriptable UART host/control control surface with clear commands, JSON support, dry-run where useful, and safe hardware behavior. |
| `uart-gui` | Human-facing GUI layered on the same clear backend concepts as the CLI, not a separate hidden flow. |

FPGA synthesis, full compile, MIF reload, programming, statistics, software
image builds, simulation, regression, and wiki generation are not separate
ad hoc human-entrypoint tool families. They are builder-owned actions selected
through repo-local builder wrappers or indirectly through friendly frontend
`frog-build -ip ...` forms.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Tool magic | Agents cannot debug hidden behavior. |
| Ambiguous errors | Agents waste loops guessing what failed. |
| GUI-only control | Blocks automation and CI/debug workflows. |
| Direct vendor command sprawl | Breaks repo-local abstraction and portability. |
| Generated artifacts as source | Makes rebuilds non-reproducible. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/tools/BKM-tools.md` | This file: tool philosophy, CLI contract, and error style. |
| `wiki/tools/frog-build/PRD.md` | User-facing requirements for the build frontend. |
| `wiki/tools/frog-build/specs.md` | Technical contract for build frontend flags and routing. |
| `wiki/tools/uart-cli/PRD.md` | UART CLI user requirements. |
| `wiki/tools/uart-cli/specs.md` | UART CLI commands, JSON, dry-run, and error contract. |
| `wiki/tools/uart-gui/PRD.md` | UART GUI user requirements. |
| `wiki/tools/uart-gui/specs.md` | UART GUI behavior and backend alignment contract. |
| `tools/build/` | Python builder project and CLI implementation. |
| `tools/uart_ctrl/` | UART CLI/GUI implementation. |
| `tools/ci_check/` | Bootstrap and policy checks. |
| `tools/wiki_creator/` | Wiki generation tool implementation. |
| `tools/stats/` | Statistics collection and reporting helpers. |

CLI JSON output, dry-run behavior, actionable errors, and builder-owned routing
are part of this BKM.

## How Issues Should Reference This BKM

Name `wiki/tools/BKM-tools.md` when an issue changes tool philosophy or shared
CLI/error expectations. Also name the concrete tool PRD/spec directory being
filled, such as `wiki/tools/uart-cli/specs.md`.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| CLI contract | Flags, inputs, outputs, and exit behavior are documented. |
| Agent usability | Errors are deterministic and actionable. |
| Repo-local flow | Tool behavior routes through checked-in wrappers/configuration. |
| Validation | Tool specs define smoke, dry-run, or integration checks. |
| Spec alignment | PRD and technical specs evolve together when behavior changes. |
