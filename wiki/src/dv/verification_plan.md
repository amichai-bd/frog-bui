# Verification Plan

This plan describes how FROG verification builds confidence in the current CPU,
memory, peripheral, software-image, and board-facing platform contracts.

Use it to understand what is checked, where checking occurs, what counts as
evidence, and which limitations still prevent a stronger claim. Detailed
component behavior remains in the linked testbench, regression, RTL, software,
and FPGA specifications.

## Objectives And Scope

FROG verification combines focused component tests with architectural CPU
comparison and executable software integration. The plan covers:

- component behavior for memory, MMIO, UART host/control, PS/2, and VGA;
- RV32I-based CPU execution, hazards, control flow, loads/stores, bounded CSR
  operations, illegal-instruction traps, and `mret`;
- committed-instruction comparison against an independent reference model;
- generated software-image contracts and CPU/SoC execution;
- regression selection, diagnostics, and confidence evidence; and
- the boundary between portable checks, licensed simulation, and physical FPGA
  validation.

The plan does not treat activity, compilation, a dry-run, or an artifact build
as proof that target behavior executed. It also does not replace the owning
[DV methodology](BKM-dv.md), [testbench methodology](tb/BKM-tb.md),
[regression contracts](regression/README.md), or component specifications.

## Verification Architecture

The committed-instruction stream is the CPU confidence backbone. The RTL
publishes `retire_Q104H` only when `retire_valid_Q104H` identifies an instruction
that completed and was not killed by reset, a stall bubble, branch flush, trap
redirect, debug hold, or another squash. The testbench then:

1. drives legal interface-level stimulus through BFMs and drivers;
2. observes public interfaces and retire events through passive monitors;
3. converts qualified retire samples into an ordered committed stream;
4. steps an independent architectural model once per committed event; and
5. compares expected and observed architectural effects in the scoreboard.

Targeted component tests and assertions check cycle-level protocols that do not
belong in the architectural model. CPU pass/fail remains based on public commit
behavior rather than private pipeline timing.

### Testbench Responsibilities

| Component | Responsibility |
| --- | --- |
| Environment | Composes the active/passive components and owns end-of-test policy. |
| Agent | Groups protocol-specific BFM, driver, and monitor behavior. |
| BFM | Provides legal task-level access to clocked DUT interfaces. |
| Driver | Translates test intent into BFM operations. |
| Monitor | Samples public DUT behavior without driving it. |
| Retirement tracker | Publishes only `retire_valid_Q104H` committed events. |
| Reference-model hook | Owns independent PC, registers, program/data memories, and instruction execution. |
| Scoreboard/checker | Compares expected and observed fields and emits actionable mismatch context. |
| Coverage | Records exercised behavior without becoming the pass/fail source. |

The concrete contracts are documented in [Environment](tb/env.md),
[Agent](tb/agent.md), [BFM](tb/bfm.md), [Driver](tb/driver.md),
[Monitor](tb/monitor.md), [Retirement Tracker](tb/retirement-tracker.md),
[Reference Model](tb/reference-model.md), and [Scoreboard](tb/scoreboard.md).

## CPU Architectural Verification

### Datapath, Control, And Memory Acceptance

CPU tests observe fetch at `RV_RESET_PC`, decode PC/instruction validity,
operand/immediate/ALU behavior, and the public retire stream. Directed cases
must demonstrate:

| Acceptance case | Required behavior |
| --- | --- |
| `alu-writeback`, `x0-write-suppression` | One committed event carries the expected PC, destination, and result; writes to x0 are suppressed. |
| `raw-forward-q103h`, `raw-forward-q104h`, `raw-regfile-bypass` | Consumers receive Q103H forwarding, Q104H forwarding, and register-file bypass without NOP padding. |
| `branch-taken-redirect`, `branch-not-taken` | Taken control flow redirects and suppresses the wrong path; not-taken flow commits sequentially. JAL/JALR return the correct link. |
| `debug-hold` | No instruction retires while held, and release loses or duplicates no commit. |
| `dmem-word-store-load`, `narrow-load-sign-zero` | Word and narrow signed/unsigned accesses publish correct register and `mem_*` effects with byte enables. |
| `mmio-ledr-sw-key`, `imem-data-load` | MMIO LEDR writes and switch/key reads use the board-register contract; instruction-memory data reads return the selected word. |
| `load-use-stall`, `debug-hold-over-load` | The hazard is observed, completing-load forwarding wins, and held operands/writeback remain correct through stall or debug hold. |

The legacy category-tagged `-rv32i_smoke` remains a fast compatibility smoke.
The conformance claim is owned by eleven focused assembly programs and
`wiki/src/dv/tests/rv32i-conformance-matrix.md`. Every descriptor declares its
intent, tags/checks, timeout, signature, exact trap count, and regression level;
shared architecture/linker/memory-map/testbench defaults live once in
`suite.json`. Real execution builds the program, verifies its generated image,
compares every retirement, and requires the declared signature.

### Retirement And Reference-Model Comparison

Each committed event steps the model exactly once. The scoreboard compares:

- PC and raw instruction;
- destination register enable/index/data, including x0 suppression;
- memory address, read/write data, access width, and byte enables;
- trap, cause, and CSR-visible effects when applicable; and
- final signatures or public side effects owned by the test.

The model independently decodes raw instruction bits into a DV-owned
architectural instruction kind and names that kind in diagnostics. It supports
the matrix-claimed LUI/AUIPC, register/immediate ALU, signed/unsigned branch,
JAL/JALR, byte/half/word load/store, FENCE/FENCE.I, CSR, trap, and `mret`
behavior. Complete legal fields include R-type `funct7`, shift upper bits,
JALR `funct3`, memory widths, FENCE/FENCE.I ignored fields, and reserved
MISC-MEM `funct3` values. Unsupported words predict one cause-2 trap rather than a state mutation.

The bounded CSR path covers all six CSR instruction encodings, supported,
read-only, and unknown CSR legality, exact illegal-instruction trap state, and
`mret`. The model also predicts causes 0/4/6, fault PC, bad target/address, and
suppressed faulting effects. A taken branch must flush a wrong-path illegal
word. Focused programs require exact trap counts of twenty-two reserved/illegal,
six reserved-MISC-MEM, and eleven alignment events. The CSR component test retains
counter, mask, inhibit, rollover, trap exclusion, and LFSR ownership.

Mismatch diagnostics include commit index, PC, instruction, expected and
observed register/memory/trap fields, and CSR context where relevant. A labeled
intentional mismatch probe demonstrates that diagnostic format without turning
the passing architectural run into a failure.

## Component Verification

### MMIO And Board Registers

The `-mmio_smoke` component test checks LEDR and HEX0-HEX5 reset and read/write
mirrors, live switch/key reads, ignored writes to read-only inputs, full-word
and supported byte-lane writes, reserved-bit masks, unmapped accesses, and
Q104H response hold while `ready_Q103H` is low. Held writes have no premature
side effects; the first ready-high edge advances the request. Failures report
expected/actual data, request fields, ready state, and cycle.

### UART And Debug Transport

The `-uart_host_smoke` builder action feeds raw packet bytes through the parser. A
passive monitor uses a DV-owned CRC implementation and a checker compares every
public transaction field. Cases include ping, read/write, burst read/write, bad
CRC and recovery, reserved opcode, invalid length, truncated-packet timeout and
recovery, and reset during a partial packet. Host-control cases cover live
unhalted memory access, multi-cycle ready backpressure, confirmed explicit halt,
memory read/write and IMEM load requests, reset-PC qualification, and resume.

The same executable smoke sends packetized application-input through the common
serial parser/dispatcher. It checks one-to-four-byte ordering, CPU pop while
running, full-FIFO atomic busy rejection, error clear, and that malformed,
ping, and host-memory traffic cannot enqueue input. `-mmio_smoke` checks status
packing, reserved TX behavior, and that input pop/control pulses occur only on
accepted lane-zero MMIO accesses.

`-vga_smoke` adds simultaneous CPU/host DMEM and MMIO accesses, same-word
deferral, VGA single-port arbitration, and host readback. Failed-beat burst
termination remains a gap. The level1 `uart-application-input-soc-software` test
serializes a real packet through the dispatcher and FIFO, observes the CPU's
retired UART RX-data MMIO read, proves retirement before/during/after input, and
requires zero host-memory, halt, and reset-PC activity. Physical UART/link and
DE10-Lite acceptance remain separate hardware evidence.

### PS/2 Input And FIFO

The `-ps2_smoke` test drives non-harmonic serialized start/data/parity/stop
frames across the synchronized pin boundary and observes the FIFO through MMIO.
It checks the sticky synchronized-clock falling-edge diagnostic before frame
completion, while receive is disabled, after diagnostics clear, and when a new
edge coincides with clear. It also checks good and invalid-start frames, empty
and held reads, pop-on-accepted
read, simultaneous full-FIFO pop/receive, all counts zero through eight,
ordered drain, overflow/drop policy, per-entry and sticky parity/frame errors,
independent and same-edge clear priorities, held/partial writes, read-only and
reserved behavior, disable-state preservation, completion at the disable
boundary, and partial-frame abandonment. Simulation proves the digital
synchronizer/MMIO contract, not that an electrical edge reaches a physical
DE10-Lite pin.

### VGA Memory, Pixels, Timing, And CDC

The `-vga_smoke` test uses independent CPU and 25 MHz clocks and crosses the
complete memory-subsystem VGA boundary. It checks full and partial text/font
writes and reads, an asymmetric bit-0-leftmost foreground pixel followed by a
background pixel, 800x525 sync timing and polarity, RGB blanking, and
CPU-visible raster status after CDC
settling. Frame-image comparison and physical monitor acceptance remain gaps.

## Software And SoC Integration

### Software-Image Contracts

Checked-in selectors and hosted builds prove source selection, RISC-V
compilation/linking, memory placement, hashes, and generation of IMEM, DMEM,
VGA-text, and VGA-font artifacts. Dry-run validates only the plan. Host
execution of a helper or demo is not CPU/SoC execution evidence.

The `c-smoke` platform checks cover bounded text/font access, Set-2 make/break
and prefixes, Shift/Caps behavior, extended and unknown keys, console filtering,
ordering, capacity, polling, caller-owned cursor/control boundaries, formatted
output, checked integer parsing, bounded line editing, scan assignment counts,
safe `%s`, and default stdio equivalence for PS/2/UART source adapters. Its
level1 SoC test executes those checks, compares every retire,
and observes the passing signature plus final VGA state. Demo contracts additionally check:

| Selector | Portable contract evidence |
| --- | --- |
| `mmio-basic` | LEDR, six HEX mirrors, VGA color, and signature `0x4d4d494f`. |
| `vga-pixel-smoke` | Banner, custom glyph data, placed codepoint, VGA color, and signature `0x56474150`; level1 also executes the image and observes timed scanout. |
| `console-demo` | Host tests exercise strict decode, tri-state sources, ownership/recovery, and source-free event projection; level1 combines serialized PS2 and packet-UART Set-2 input before checking `FROG CONSOLE` and signature `0x434f4e53`. |
| `hello-name` | Minimal public stdio consumer; level1 runs identical `Ada` interaction through serialized PS/2 and packet-UART input and checks exact prompt/echo/greeting VGA cells plus signature `0x48454c4f`. |
| `hello-name-explicit` | Same executable behavior with every polling/translation/line/format layer local and no includes; directly runnable through the shared hello-name SoC test. |
| `tetris-game` | Hosted C checks execute deterministic tetromino, move/rotate/drop, lock, clear, score/level, and game-over rules; level1 sends serialized packet-UART Set-2 events through the running SoC and checks the five-O two-line clear in live VGA text state. |
| `uart-application-input` | A focused target image polls UART status, consumes `0xa5` through `frog_uart_getc`, retires before/during/after the serialized packet, and writes signature `0x5541494e`. |
| `fpga-demo` | Source/artifact wiring and initialized signature symbol `0x46504741`; no simulation selector. |
| `snake-game` | Source/artifact wiring, public console/display dependencies, and initialized signature symbol `0x534e414b`; no simulation selector. |
| `dino-game` | Source/artifact wiring, public console/display dependencies, and initialized signature symbol `0x44494e4f`; no simulation selector. |
| `tic-tac-toe` | Source/artifact wiring, public console/display dependencies, and initialized signature symbol `0x54494354`; no simulation selector. |
| `tetris-game` | Source/artifact wiring, public console/display dependencies, and initialized signature symbol `0x54455452`; no simulation selector. |

### Executable SoC Tests

The [SoC integration contract](tests/soc-integration.md) loads all four binaries
from one generated manifest after poisoning memories. It compares every
supported committed instruction through the same independent model, terminates
on the declared signature write, and then checks public side effects.

`c-smoke` executes the platform/console self-check and observes its signature
and bounded VGA effects. Its reference path uses the retired read value for
live switch, key, VGA-status, UART-status/data, and PS2 words while continuing
to model writable board mirrors independently. `mmio-basic-soc-software` checks LEDR, HEX0-HEX5, VGA
color, and the DMEM signature. The illegal trap runtime executes all six CSR encodings and the
three expected illegal traps. `vga-pixel-soc-software` checks the written text
and font storage, foreground/background/blank pixels, active-low sync widths,
and CPU-domain status after CDC settling. `console-demo-soc-software` drives
serialized PS2 frames and packet-UART Set-2 bytes, including malformed-entry
recovery, a queued source change during PS2 `E0`, and alternating complete
events, then checks the translated text, color, signature, and final PS2 public
state. `uart-application-input-soc-software`
serializes the packet protocol through UART RX and proves live CPU FIFO/MMIO
consumption without any debug-control side effect.
`hello-name-soc-software` runs two independent SoCs from one generated image,
drives physical PS/2 serial frames into one and packet-UART Set-2 bytes into the
other, and requires identical `Ada` prompt, echo, greeting, signature, and
retire results. The explicit selector reuses this test on demand.
`tetris-game-soc-software` uses a descriptor-owned polling-delay define only to
reduce simulation wall time. It observes the inert landing page, drives complete
packet-UART Set-2 taps through the real dispatcher/FIFO and common keyboard
event API, proves horizontal movement and hard drop add no points, and places
the five opening O pieces. Hosted executable rules separately prove rotation
and soft drop leave score at zero. The SoC test observes the far-left lock plus
lock-only score `000020`, lines `002`, level `02`, speed `350MS`, dotted grid,
filled active, outlined ghost glyphs, cleared bottom rows, and the exact
next-piece preview through live VGA host reads while the CPU keeps retiring.
The companion hosted C test proves active and locked four-cell pieces each
render as exactly four seamless visible block pairs using the same block glyphs.
The common harness
centralizes controlled
memory hierarchy used only for poison/load/sentinel setup. A verified
`-prebuilt` path remains split-host diagnostic evidence and must validate
current selector/source/header/linker/map inputs and artifact hashes before
simulation; a fresh build passes the same generated-manifest validator.

## Environments, Backends, And Assertion Limits

| Environment | Evidence it can provide | Important limitation |
| --- | --- | --- |
| Hosted Python/CI | Static source/config validation, unit tests, dry-run plans, cross-compilation, artifact contracts, and generated reports. | No licensed RTL simulation or physical board execution. |
| ModelSim ASE | RTL compilation and procedural directed simulation. | Compiles `FROG_ASSERT*` properties but does not evaluate them (`vsim-8311`). |
| Questa/self-hosted simulator | Procedural simulation plus supported assertion evaluation. | Requires a licensed registered runner. |
| DE10-Lite hardware | Physical clocks, reset, pins, UART/PS2/VGA, and visible board behavior. | Requires builder-owned FPGA flows and explicit hardware acceptance evidence. |

Because ModelSim ASE does not evaluate the shared SVA properties, directed
testbenches procedurally mirror essential protocol, hold, ordering, known-value,
and retire invariants. A compile result must never be reported as assertion
execution. FPGA synthesis, timing analysis, programming, and board observation
are separate evidence owned by the [DE10-Lite board contract](../fpga/de10_lite/board.md).

## Regression And Gating

Suite membership is owned by `cfg/ci/dv_regressions.json`, not embedded in
tests. [Level 0](regression/level0.md) is the fast component/architectural gate.
[Level 1](regression/level1.md) includes Level 0 and adds structured-DV compile,
software-image contracts, executable SoC software, and conformance stress.
[Level 2](regression/level2.md) includes Level 1 and adds FENCE and precise
misalignment policy. Hosted CI validates its schema, expansion, and dry-run
contract, with every selected entry remaining `planned`. Real Level 2 execution
is manual, scheduled, or requested before merge while no simulator runner is
registered. A registered simulator runner and measured reliable runtime are
prerequisites before Level 2 can become a required live merge gate.

The builder expands included levels in manifest order, enforces per-test
timeouts and required markers, and stops after the first failure. Overall
runtime budgets and runner fields are planning/scheduling metadata, not an
aggregate timeout or proof of runner identity. Executed runs preserve per-test
logs plus stable JSON and Markdown summaries as defined by the
[report format](regression/report-format.md). Failure evidence identifies the
label, selector or software image, seed/config when applicable, exact command,
reason, preserved artifacts, and configuration-owned next debug surface.

Hosted CI validates manifests and dry-run plans; planned tests remain
`planned`, never `passed`. Real Level 0, Level 1, and configured Level 2 require
the self-hosted simulator/toolchain environment. Read the generated
summary and first-failure log before rerunning an individual label.

## Evidence And Closure Criteria

| Evidence state | Meaning |
| --- | --- |
| Static | Source, interface, configuration, or link contract was inspected or validated without compiling target behavior. |
| Planned | A dry-run resolved inputs and commands but executed no compile, simulation, or hardware action. |
| Compiled | Sources were accepted by the relevant compiler; runtime behavior and assertions are not thereby proven. |
| Simulated | A named test executed in a stated backend and all procedural/checker markers passed; assertion evidence is claimed only when the backend evaluates it. |
| Software built | Target sources compiled and linked and required image artifacts were generated; this is not CPU execution. |
| Hardware observed | A named image and build ran on the DE10-Lite and the specified physical effects were observed. |

A verification claim is complete only when it names the test or flow, backend,
inputs/configuration, result, and retained log/report or observable hardware
evidence. Dry-run, compile, simulation, software-build, and hardware evidence
must remain distinguishable in CI, PRs, and handoffs.

## Coverage And Known Gaps

Current coverage is primarily directed functional coverage expressed through
case lists, required markers, committed-event counts, and component check
counts. It does not yet constitute a complete functional or code-coverage
closure model. Coverage records what ran; checkers and scoreboards determine
pass/fail.

Known gaps include:

- interrupts and broader exception or privileged behavior outside the bounded
  illegal/instruction-alignment/load-alignment/store-alignment CSR/trap subset;
- formal/external compliance, exhaustive encoding/value sweeps, and unsupported ISA extensions;
- broader randomized, constrained-random, functional-coverage, and code-coverage
  closure;
- the UART host/control end-to-end cases listed in its component section;
- VGA frame-image comparison and physical-monitor acceptance;
- physical UART-link reliability/board acceptance and wider interactive console cases;
- full assertion execution when only ModelSim ASE is available; and
- FPGA timing, programming, and physical-board evidence where the owning board
  and FPGA specifications require it.

New capabilities must update this plan or their owning linked specification,
add focused checking at the lowest useful level, register appropriate regression
coverage, and state the strongest evidence actually obtained.

## Issue #133 Structural And Storage Coverage

Hosted `-rtl_compile` runs a token-aware structural check with positive and negative fixtures; it reports diagnostics rather than claiming simulation. Self-hosted `-regfile_smoke` directly covers all register-file structure and unknown-address behavior, while existing RV32I smoke covers producer distances. `-vga_smoke` first initializes every text/font location through its testbench-owned host port, then checks text/font full and partial byte writes plus a full known-output scan, so it no longer depends on RTL `initial` storage state. PS2, UART, and VGA status/color CDC behavior remains covered by their directed component tests. On 2026-08-14, the #32 builder actions ran on the required licensed split host (Windows Quartus 25.1std, WSL RISC-V GCC): synthesis verified IMEM/DMEM and all eight VGA M9K lanes, and full compile passed with positive setup/hold/recovery/removal/pulse-width slack. The matching detached `origin/main` build proved no #133 timing, resource, or memory-inference regression.


## Canonical Memory-Map Verification

Hosted CI runs `tools.build.test_memory_map` and builder
`-memory_map_check -json` before RTL/DV work. Negative fixtures cover overlap,
alignment, duplicate names, out-of-region offsets, masks, field overlap,
malformed numbers, and stale consumers. DV testbenches consume generated
`rv_pkg` constants or canonical manifest metadata; a literal used solely as a
protocol stimulus is not an architecture assertion. Dry-run/config checks may
report PASS only when the canonical parse and generated drift check pass.

## Analog Joystick Coverage

`mmio-register-smoke` checks digital ADC response capture through CPU/host MMIO,
including reset, backpressure, changing axes, all write masks and held reads.
`c-smoke` exercises both public accessors on the CPU and independently checks
HEX echoes and live host reads. The host C harness exhausts raw API values and
reserved masks. No analog primitive simulation is claimed; physical acceptance
is described in `wiki/src/fpga/de10_lite/joystick.md`.

Joystick SW extends the existing level0 MMIO smoke with synchronized pin input,
press/release debounce and bounce, reset while held, 250000-cycle default timing,
read-only CPU/host behavior and response hold. The host C and SoC c-smoke API
checks include the new read-only status while retaining all X/Y checks.
