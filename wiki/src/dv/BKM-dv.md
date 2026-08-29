# DV

This page defines the DV philosophy, test strategy, regression style, and reference-model comparison expected by FROG workshop issues.

Use this page when planning verification strategy or confidence closure. Focus on the committed-instruction comparison model for CPU work and the clear split between drivers, monitors, scoreboards, reference models, checkers, coverage, and regressions.


## Philosophy

FROG DV should look like a small, practical UVM-style environment without
depending on the UVM package. The structure should be familiar to verification
engineers and readable to AI agents: environments, agents, BFMs, drivers,
monitors, scoreboards, reference models, checkers, tests, coverage, and
regressions each have a clear role.

The goal is not to build a framework for its own sake. The goal is separation of
responsibility so tests stay focused and failures are diagnosable.

For CPU verification, the most important architecture is not the generic
component names. The CPU flow should be built around a strong RV32I reference
model and an architectural commit stream. The RTL publishes a retire event only
for an instruction that completed and was not killed by speculation, branch
flush, trap redirection, reset, debug hold, or another pipeline squash. The
reference model is stepped at the same committed-instruction boundary, and the
scoreboard compares the committed architectural effects.

## Lightweight UVM-Style Structure

| Component | Expected Role |
| --- | --- |
| `env` | Top-level composition of agents, BFM, monitors, scoreboard, checkers, reference model, and configuration. |
| `agent` | Groups protocol-specific driver/monitor/BFM pieces and supports active/passive modes. |
| `bfm` | Owns cycle/protocol-level tasks for driving and observing an interface. |
| `driver` | Converts test intent or sequences into BFM/interface stimulus. |
| `monitor` | Passively samples DUT behavior and publishes transactions/events. |
| `scoreboard` | Compares expected and observed behavior and reports actionable mismatches. |
| `reference-model` | Predicts architectural behavior at the right abstraction level. |
| `checkers` | Encodes immediate, temporal, end-of-test, and consistency checks. |

This structure is summarized in `wiki/src/dv/tb/BKM-tb.md`. Add separate
component specs only when an issue has concrete behavior to capture.

## Test Strategy

DV tests should be multiple focused tests, not one monolithic run.

| Test Class | Expected Purpose |
| --- | --- |
| Component tests | Standalone UART, VGA, PS2, memory, CPU-facing peripheral, or common protocol tests. |
| CPU tests | RV32I/core CPU architectural behavior and hazards. |
| SoC integration tests | CPU plus software image plus memory/MMIO/UART/VGA/input behavior. |
| Negative tests | Illegal instructions, malformed packets, protocol errors, and timeout paths. |
| Software-image tests | C/assembly programs used as stimulus through the CPU and memory image flow. |

RV32I product claims require encoding-level traceability in
`wiki/src/dv/tests/rv32i-conformance-matrix.md`. Each claimed instruction or
policy must name readable executable source, legal and negative fields, oracle,
retire fields, regression level, and residual risk. Decode presence or a
successful compile is not architectural evidence.

## CPU Reference Model And Commit Scoreboard

The RV32I CPU flow must use a reference model and scoreboard. The reference
model predicts expected architectural behavior for the same instruction stream
the RTL commits. The scoreboard compares expected behavior against observed RTL
commit events, not speculative pipeline activity.

For the CPU, comparison happens at architectural retirement points rather than
every internal microarchitectural cycle. A retirement point means the instruction
has completed and its architectural side effects are allowed to become visible.
Instructions that were fetched, decoded, stalled, flushed, trapped before commit,
or otherwise killed must not appear as committed instructions.

Useful comparison fields include:

| Field | Why It Matters |
| --- | --- |
| PC | Proves control flow and trap/redirect behavior. |
| Instruction | Identifies the committed operation and keeps DUT/model streams aligned. |
| Commit valid/kill state | Proves only non-speculative completed instructions are checked. |
| Register writeback | Proves architectural register state, including x0 suppression. |
| Memory-visible effects | Proves loads, stores, byte lanes, and MMIO-visible behavior. |
| Trap/exception state | Proves illegal instruction and CSR/trap behavior at the commit boundary. |

This keeps DV resilient to implementation changes while still checking the CPU
contract. Internal pipeline assertions and component tests may check private
cycle-level behavior, but the main CPU confidence path is committed-instruction
comparison.

## Regression Levels

Regression levels are part of the normal DV contract.

| Level | Expected Use |
| --- | --- |
| `level0` | Fast smoke checks for compile, reset, basic CPU/component behavior, and normal iteration. |
| `level1` | Broader directed and integration checks used for review confidence. |
| `level2` | Longer or wider regressions used before milestone/integration confidence. |

Test selection follows a simple rule: `level0` is always fast and reviewable,
`level1` broadens confidence for PR review, and `level2` is reserved for longer
milestone or integration confidence. Reports should identify pass/fail/timeout
status, the failing command, the test name, and enough trace context to debug
without rerunning blind. Executed level0/level1/level2 reports also identify the
selector or software image, seed/config when applicable, per-test log,
preserved artifacts, and a likely next debug surface. The stable JSON/Markdown
contract lives in `wiki/src/dv/regression/report-format.md`.

CPU selection is checked in at `cfg/ci/dv_regressions.json`. Run it through
`python tools/build/frog_builder.py -regression -level level0|level1|level2`;
do not encode suite membership in testbench sources. Higher levels include the
lower levels, and complete per-test logs belong below the manifest-owned root or in
retained CI artifacts. Overall budgets and runner names are policy metadata;
the builder enforces per-test timeouts, required markers, and fixed fail-fast
execution. Detailed contracts live in `wiki/src/dv/regression/`.

## Executable Software-Image Evidence

An executable SoC selector must consume one current generated manifest, poison
and load all declared memories through one reusable adapter, compare every
supported committed instruction, terminate only on a declared signature or
timeout, and compose selector-specific public oracles. A test top must not own
arbitrary deep RTL paths. Dry-run is `planned`, compilation is `compiled`, and
only a completed simulation with every oracle clean is `passed`.
A contract-only action reports `contract-pass`, is normalized as `validated`,
and is excluded from regression executed/passed counts even when the overall
regression result is clean.

Component VGA/PS2 tests stay the fastest protocol owners. Software-driven VGA
and console tests belong in level1 when they cross CPU, memory, MMIO, scanout,
or serialized-input boundaries.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| One giant testbench run | Makes failures hard to isolate and regressions expensive. |
| Cycle-by-cycle CPU microarchitecture comparison | Over-constrains implementation and fights legitimate pipeline changes. |
| Untyped monitor output | Makes scoreboards brittle and hard to debug. |
| Tests without spec intent | Produces activity without clear verification value. |
| YAML/build-file mirroring as specs | Confuses implementation mechanics with DV methodology. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/dv/BKM-dv.md` | This file: DV philosophy, test strategy, and regression levels. |
| `wiki/src/dv/verification_plan.md` | Project verification plan and closure strategy. |
| `wiki/src/dv/tb/BKM-tb.md` | Testbench component methodology. |
| `src/dv/rv_cpu/` | CPU verification environments and tests. |
| `src/dv/uart_ctrl/` | UART host/control verification. |
| `src/dv/ps2_keyboard/` | PS2/input verification. |

Non-UVM UVM-like structure, committed-instruction comparison, and regression
levels are part of this BKM.

## How Issues Should Reference This BKM

Name `wiki/src/dv/BKM-dv.md` for verification-plan, test, regression, or
reference-model issues. Also name `wiki/src/dv/tb/BKM-tb.md` when TB component
roles change. Create a separate leaf spec only when the issue has concrete
behavior beyond these BKMs and `verification_plan.md`.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Role separation | Driver, monitor, BFM, scoreboard, reference model, and checker responsibilities are clear. |
| Focused tests | New tests have a stated purpose and regression level. |
| Reference comparison | CPU tests define how expected/actual retirement behavior is compared. |
| Debug quality | Failures include enough trace/log context for an agent to fix the issue. |
| Spec evolution | DV specs evolve with RTL/SW behavior and regression changes. |
