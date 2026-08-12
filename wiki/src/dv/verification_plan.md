# Verification Plan

## TLDR

This page is about Verification Plan. This page define the project verification strategy and closure evidence.

Use this page when planning verification strategy or confidence closure. The main thing to notice is the committed-instruction comparison model for CPU work and the clear split between drivers, monitors, scoreboards, reference models, checkers, coverage, and regressions.


Purpose: define the project verification strategy and closure evidence.

## Strategy

FROG verification uses focused tests plus a lightweight UVM-style testbench.
The main CPU confidence path is architectural comparison at instruction
commit, not cycle-by-cycle matching of private pipeline signals.

## Test Classes

| Class | Purpose |
| --- | --- |
| Component | Verify UART, PS2, memories, VGA-facing blocks, and reusable protocol pieces in isolation. |
| CPU | Verify RV32I behavior, hazards, branches, traps, loads/stores, and register writeback through committed events. |
| SoC integration | Run CPU software images against memory, MMIO, UART, VGA, input, and board-facing behavior. |
| Negative | Exercise illegal instructions, malformed packets, protocol errors, and timeout paths. |

## CPU Verification Backbone

1. RTL publishes only instructions that actually commit.
2. Killed, speculative, flushed, reset, or debug-held instructions stay out of
   the committed stream.
3. The RV32I reference model executes the same committed instruction stream.
4. The scoreboard compares PC, instruction, register writeback, memory/MMIO
   effects, trap/exception state, and end-of-test state.

Assertions and component tests may check internal protocol details. CPU
architectural pass/fail should converge on the committed-instruction reference
path whenever model support exists.

## Issue #12 Datapath Smoke Observation

The issue #12 RTL baseline exposes enough source-level observability for early
DV planning before the simulator/reference-model path exists:

| Observable | Purpose |
| --- | --- |
| `imem_word_addr_Q100H` and `imem_rd_en_Q100H` | Confirms fetch starts at `RV_RESET_PC` and advances sequentially. |
| `instruction_Q101H`, `pc_Q101H`, and `instruction_valid_Q101H` inside `rv_if` | Confirms instruction response is visible at the decode boundary. |
| `rs1_data_Q102H`, `rs2_data_Q102H`, `imm_Q102H`, and `alu_out_Q103H` | Confirms register operand, immediate, and ALU datapath values can be monitored. |
| `retire_Q104H` and `retire_valid_Q104H` | Provides an early committed-event hook for smoke observation. |

This is not yet the full CPU confidence path. Issue #12 proves static source
contract and early datapath observability through `-rtl_compile`; issues
#13-#18 add full control qualification, simulation backends, reference-model
comparison, scoreboarding, and regression manifests.

## Issue #13 Control Acceptance

`src/dv/rv_cpu/smoke/control-policy.dv.json` declares the directed control cases
that must hold once a committed testbench environment exists. Each case names the
observable behavior rather than private pipeline timing:

| Case | Accepted Behavior |
| --- | --- |
| `alu-writeback` | One retire event per committed ALU instruction with the expected PC, destination register, and data. |
| `raw-forward-q103h` | A consumer one instruction behind its producer sees the forwarded Q103H result. |
| `raw-forward-q104h` | A consumer two instructions behind its producer sees the forwarded Q104H writeback value. |
| `raw-regfile-bypass` | A consumer three instructions behind its producer sees the Q104H write bypassed into its Q101H read. |
| `branch-taken-redirect` | Fetch redirects to the branch target and the single wrong-path instruction neither writes a register nor retires. |
| `branch-not-taken` | Sequential fetch is untouched and the fall-through instruction commits. |
| `debug-hold` | No retire event while held, and the retire stream resumes with no lost or duplicated instruction. |
| `x0-write-suppression` | A writeback targeting x0 never asserts the register-file write enable. |

### Retire Stream Acceptance

Retire validity is the implemented reference-model boundary:
`retire_valid_Q104H` is asserted exactly once per committed instruction. Flushed,
stalled, reset, and debug-held slots clear their valid bit upstream and never
appear in the stream. Register-file writes cannot happen without a retire event,
so the scoreboard can treat the retire stream as the complete architectural
record of register state.

### Simulator Assertion Gap

`FROG_ASSERT*` properties compile under ModelSim ASE but are not evaluated
(`vsim-8311`: SystemVerilog assertions are supported only in Questa). Until a
licensed self-hosted simulator runs the DV rung, directed testbenches must check
the same invariants procedurally instead of relying on the RTL assertions. Issue
#16 owns making these cases executable in the committed testbench environment.

Source-level RTL identifiers in DV descriptors and examples follow the
authoritative convention in `wiki/src/rtl/BKM-RTL.md`. Architectural checking
continues to prefer the public retire contract over private hierarchy names.

## Issue #14 Memory Subsystem Observation

`src/dv/rv_cpu/smoke/memory-subsystem.dv.json` names the memory shell modules
and the retire `mem_*` fields DV will eventually scoreboard. Issue #14 proves
the shell through builder `-rtl_compile` / `-rtl_compile -simulator` and a
directed scratch testbench under `workdir/` (gitignored) that procedurally
checks:

| Case | Accepted Behavior |
| --- | --- |
| `dmem-word-store-load` | A store then load retires with matching `mem_addr` / `mem_wdata` / `mem_rdata`. |
| `narrow-load-sign-zero` | LB/LBU/LH/LHU publish the extracted value on both retire `rf_data` and `mem_rdata`. |
| `mmio-ledr-sw-key` | MMIO LEDR write reaches `fpga_outputs.ledr`; SW/KEY reads reflect `t_fpga_inputs`. |
| `imem-data-load` | A load from the IMEM window returns the instruction word. |
| `load-use-stall` | `load_use_hazard_Q102H` asserts at least once for a consumer that reads a pending load. |
| `debug-hold-over-load` | Holding the pipeline over a load response does not corrupt writeback or retire. |

Those procedural checks are issue #14 evidence because ASE does not evaluate
`FROG_ASSERT*`. Issue #16 owns promoting them into the committed environment.

## Issue #21 MMIO Component Coverage

`src/dv/rv_cpu/smoke/tb_mmio_smoke.sv` is the committed directed component
test for the board-register contract. Run it with
`python tools/build/frog_builder.py -mmio_smoke` on a ModelSim/Questa host.
It checks individual LEDR and HEX0-HEX5 reset values, every board-output
register's read/write mirror, live switch/key reads, ignored writes to both
read-only inputs, full-word and supported byte-lane writes, reserved-bit masks,
unmapped reads and writes, and Q104H response hold when `ready_Q103H` is low
before each sampled rising edge. A ready-high edge is an advance even when the
current request is idle; the procedural test arms the hold on a safe falling
edge and checks both held cycles plus the first subsequent advance. Failures
print expected and actual data, request fields, ready state, and cycle count.
`-mmio_smoke -dry_run` validates only the source/command contract and reports
the test as planned. UART, VGA status, and PS2 behavior remain with their owning
component tests.

## Issue #24 VGA Component Coverage

`src/dv/rv_cpu/smoke/tb_vga_smoke.sv` drives the complete memory-subsystem VGA
boundary with independent CPU and 25 MHz clocks. Builder `-vga_smoke` checks:

| Case | Accepted Behavior |
| --- | --- |
| Text/font word access | Full-word debug writes return the same text and font data. |
| Byte-enable access | A partial byte write changes only the selected lane. |
| Glyph pixel | One set font bit produces the programmed foreground and one clear bit produces the background. |
| Raster timing | HS and VS transitions occur in the 800x525 timing sequence and RGB is zero outside visibility. |
| Status CDC | Raster-driven vertical blank appears at `VGA_STATUS[2]` after the CPU-domain synchronizer settles. |

The descriptor is `vga-display-smoke.dv.json`. Its summary marker reports
memory, pixel, and timing check counts. Level0 runs the same real simulation;
hosted `-dry_run` remains planned, not passed. Frame image comparison and
physical monitor validation remain follow-up coverage.

## Issue #25 Platform-Library Software Coverage

The existing `c-smoke` software-image selector now explicitly compiles the
MMIO, bounded VGA text/font, PS/2 Set-2 keyboard, and callback-driven console
library sources. `platform_api_smoke.c` carries target-side checks for:

| Case | Accepted Behavior |
| --- | --- |
| Text/font bounds | Valid text/font accesses read back; invalid row, column, glyph, or glyph-row accesses are rejected. |
| Set-2 make/break | Plain make emits ASCII; prefix bytes emit no event; break emits no character. |
| Modifiers | Shifted symbols, Shift letter case, Caps Lock, and Shift-plus-Caps behavior are deterministic. |
| Extended/unknown | Arrow input publishes the typed extended key with no ASCII; unsupported complete codes publish `FROG_KEY_UNKNOWN`. |
| Console capacity | Releases/modifiers are filtered, output characters preserve order, and polling consumes no byte beyond caller capacity. |

`tools.build.test_frog_builder` checks that the selector includes every runtime
source and that the target program calls both MMIO and platform self-checks.
`-software_image -dry_run` and `-software_image_sim -dry_run` validate the
checked-in plan only. They do not claim the target checks executed. Issue #27
implements the connected PS/2 MMIO source and its valid/FIFO/pop/error
behavior; Issue #28 owns CPU/SoC execution and signature observation.

## Issue #26 Software Demo Contracts

Issue #26 adds four named manifests. `mmio-basic`, `vga-pixel-smoke`, and
`console-demo` have level1 software-image contract descriptors; `fpga-demo` is
board-visible and deliberately has no software-image simulation selector.

| Selector | Portable evidence | Deferred observation |
| --- | --- | --- |
| `mmio-basic` | Host execution checks LEDR, all six HEX mirrors, VGA color, and the `0x4d4d494f` signature; hosted CI cross-compiles the image. | Issue #28 observes the signature and MMIO effects through the CPU/SoC. |
| `vga-pixel-smoke` | Host execution checks the banner, custom glyph rows, placed codepoint, VGA color, and the `0x56474150` signature; hosted CI cross-compiles the image. | Issue #28 observes VGA memory and signature effects; physical scanout remains later FPGA work. |
| `console-demo` | Host execution feeds deterministic Set-2 bytes through the callback API, checks `FROG CONSOLE` in text memory, and checks the `0x434f4e53` signature. | Issue #27 supplies the connected PS/2 source; Issue #28 observes CPU/SoC effects. |
| `fpga-demo` | Builder dry-run and hosted cross-compile prove source/artifact wiring and the initialized `0x46504741` signature symbol. | Issues #31-#35 own board integration, reload, programming, and physical behavior. |

The three new level1 entries run the same builder-owned bootstrap contract as
the existing `c-smoke` entry; they do not run an RTL simulator. Hosted real
software-image builds prove RISC-V compilation/linking and all four MIF outputs,
not program execution. UART remains only the host debug/load path, and no demo
claims CPU execution of UART console or PS/2 FIFO/ready behavior.

## Issue #27 PS2 Component And MMIO Coverage

`src/dv/ps2_keyboard/tb/tb_ps2_keyboard_smoke.sv` drives serialized PS/2
clock/data frames into the synchronized receiver and observes the resulting
FIFO through `rv_mmio`. Builder `-ps2_smoke` checks:

| Case | Accepted behavior |
| --- | --- |
| Pin timing and framing | Non-harmonic pin timing walks relative to the system clock, a good start/eight-data/parity/stop frame publishes one entry, and an invalid high start publishes no entry while recording frame-error history. |
| Accepted read | Empty accepted and held reads return zero without side effects. Occupied `PS2_DATA` returns the oldest entry and pops once only when `ready_Q103H` advances; held reads do not pop. A simultaneous full-FIFO pop/receive keeps eight ordered entries and places the new event at the tail. |
| Error frames | Bad parity and bad stop are retained per entry and set the matching sticky plus aggregate status bits. |
| FIFO policy | Every encoded count from zero through eight and back to zero is checked. Eight entries preserve order through complete drain; the ninth is absent, existing data stays intact, and sticky overflow asserts. |
| Control/read-only | Independent clears preserve the state owned by the other control; clear-FIFO dominates a same-edge receive and a same-edge new error survives clear-errors. Held writes have no effect before acceptance. Low-byte and halfword writes update enable/W1P fields, upper-byte writes are ignored, disabling preserves queued/sticky state, a completion-boundary event is retained, and a partial frame is abandoned. Data/status writes and reserved bits remain inert/zero. |

The descriptor is `src/dv/ps2_keyboard/ps2-keyboard-smoke.dv.json`, and the
stable level0 label is `ps2-keyboard-smoke`. Hosted `-dry_run` reports planned,
not passed. ModelSim ASE executes the procedural checks but does not evaluate
the shared SVA macros. CPU/SoC execution of the software adapter remains #28.

## Issue #28 SoC Software Integration

`src/dv/rv_cpu/tests/tb_soc_software_mmio_basic.sv` executes the real
`mmio-basic` image through the CPU and complete memory subsystem. It loads all
four generated memory regions, compares every committed instruction through
the Issue #17 reference path, stops on the declared DMEM signature write, and
checks LEDR, HEX0-HEX5, and VGA color state. The detailed test contract is
`wiki/src/dv/tests/soc-integration.md`.

The integration test found and covers a load-use corner case in which an older
forwarded source could leave the forwarding window while the consumer was held
for a load. `rv_exe` preserves resolved Q102H operands across that stall, while
the completing Q104H load retains forwarding priority. Compiled software needs
no NOP padding.

The stable level1 label is `mmio-basic-soc-software`. Normal execution builds
the image and runs ModelSim/Questa on one self-hosted runner. `-prebuilt` is a
split-host diagnostic that verifies generated-manifest, source, and artifact
hashes before simulation; `-dry_run` remains planned evidence only.

## Issue #22 UART/debug component coverage

`src/dv/uart_ctrl/tb/tb_uart_debug_smoke.sv` feeds packet bytes into the
committed parser. The passive monitor independently reconstructs expected
transactions from raw bytes with a DV-owned CRC implementation; the checker
compares all public fields. Directed cases cover ping, read, write, burst-read,
burst-write, bad CRC and recovery, reserved opcode, invalid length, truncated
packet timeout and recovery, and reset during a partial packet. The same test
checks halt-required rejection, confirmed halt, one-cycle debug-memory read,
write and IMEM load-image requests, burst request, reset-PC qualification, and
resume through `rv_uart_debug_ctrl`. Run `python tools/build/frog_builder.py -uart_debug_smoke` on
ModelSim/Questa. Hosted-safe `-dry_run` checks source, descriptor, monitor, and
checker contracts while explicitly reporting simulation as not run. Full
memory readback/byte-enable scoreboarding, failed-beat burst termination,
serial response decoding, framing-error injection, and connected CPU/IMEM/DMEM
image execution remain follow-up gaps; Issue #23 adds host integration.

## Issue #15 RV32I Directed Smoke

`src/dv/rv_cpu/smoke/rv32i-smoke.dv.json` and
`src/dv/rv_cpu/smoke/rv32i/` provide category-tagged directed coverage. Run:

```text
python tools/build/frog_builder.py -rv32i_smoke
```

| Category | Accepted Behavior |
| --- | --- |
| `arith` | LUI/AUIPC/ADDI/ADD/SUB/logical/shift retire expected `rf_data`. |
| `branch` | Taken branches flush the wrong-path instruction; not-taken keeps fall-through. |
| `jump` | JAL/JALR write the link register and redirect; wrong-path is flushed. |
| `load_store` | SW/LW/LB/LBU match retire `mem_*` fields; load-use stall fires at least once. |

On failure the simulation log prints `FAIL category=<name> ...` so the broken
instruction class is obvious without a waveform.

## Issue #16 Structured Testbench Path

The RV32I smoke now enters through `rv_cpu_env` instead of placing stimulus,
observation, and checking in the test top. Typed observations flow from the
passive monitor to `rv_cpu_retirement_tracker`; only samples qualified by
`retire_valid_Q104H` become committed events. The tracker sends that ordered
stream to the directed scoreboard and the issue #17 reference-model hook.

The level0 pass condition remains the 36 expected architectural retire events,
the required load-use observation, no unexpected non-NOP drain event, and no
timeout. Generic monitor observations may include lower-level signals for
component checks, but only the tracker output contributes CPU architectural
events. `-dv_compile` validates the component structure, while
`-rv32i_smoke` compiles and runs the structured path on a self-hosted simulator.
`cfg/ci/dv_regressions.json` registers that selector in `level0` and reserves
empty `level1` and `level2` lists for later issues; tests do not encode their
own regression selection policy.

## Issue #17 Architectural Reference Comparison

The level0 RV32I smoke now derives expectations from an independent
architectural model instead of a hand-authored retire table. The model owns its
own PC, registers, program image, and data-memory image and supports every
instruction class currently accepted by the baseline RTL decode: LUI/AUIPC,
register/immediate ALU operations, signed/unsigned branches, JAL/JALR, byte,
halfword, and word loads/stores.

Each `retire_valid_Q104H` event steps the model exactly once. The scoreboard
compares PC, instruction, register writeback, memory effect fields and byte
enables, plus trap/cause fields. Instructions suppressed by reset, debug hold,
stall bubbles, branch flush, or another kill never reach the tracker and never
step the model. The test also prints a labeled intentional mismatch probe so
reviewers can verify the expected/actual diagnostic format without failing the
passing architectural run.

Issue #130 extends that independent raw-instruction path with all six CSR
encodings, supported/read-only/unknown CSR legality, exact illegal trap state,
and `mret`. A taken branch flushes an illegal word; monitor checks reject retire
during reset/debug hold; executable recovery requires exactly three trap
retires. Counter reset/inhibit/rollover/trap/stall/debug-hold rules are checked
independently in the focused CSR component test. Scoreboard mismatch context
includes commit, PC, instruction, CSR address, expected/observed values, and
trap fields.

FENCE, misaligned-access policy, interrupts, and other exception/privileged
behavior remain deferred.

The model accepts only complete legal RV32I encodings for its supported subset.
Full R-type `funct7`, shift-immediate upper bits, and JALR `funct3` are checked;
M-extension and reserved encodings are unsupported. A DV-owned full-instruction
enum separates independent raw-instruction decode from architectural execution.
Focused ModelSim checks prove legal enum mappings and prove illegal encodings do
not change model PC, registers, DMEM, or the observed-commit count.

## Regression Closure

| Level | Use |
| --- | --- |
| `level0` | Fast compile/reset/smoke checks for normal iteration. |
| `level1` | Broader directed and integration tests for PR confidence. |
| `level2` | Longer milestone checks and wider integration confidence. |

Every regression report should name the selected level, command, result,
failing test, and artifact or log path needed for debug.

Issue #18 implements the checked-in `frog.dv_regressions.v1` manifest and the
builder command `-regression -level level0|level1`. Level0 selects the real
`uart-debug-smoke`, `mmio-register-smoke`, `ps2-keyboard-smoke`,
`vga-display-smoke`, and `cpu-rv32i-smoke` simulations. Level1 includes level0 and adds the
structured CPU TB simulator compile plus the current `c-smoke` software-image
integration contract. Stable labels, runtime budgets, runner classes, per-test
timeouts, and required output markers are owned by the manifest; tests do not
select their own regression level.

Overall `runtime_budget_seconds` and per-test `runner` values are planning and
CI-scheduling metadata. The builder reports runner requirements without
verifying runner identity and enforces only each `timeout_seconds` value. It
consumes `reporting.output_root` for generated logs and uses fixed fail-fast
execution. Issue #20 publishes normalized pass/fail/planned counts and paths
through `cfg/ci/stats_collection.json`; hosted dry-runs remain visibly planned.

Hosted CI validates the manifest through bootstrap config QA and level0/level1
dry-runs. Real simulator regressions remain on a registered self-hosted
ModelSim/Questa runner: level0 is
`required-code` when that runner exists, while level1 is nightly,
pre-merge-on-request, or manual. See `regression/level0.md`,
`regression/level1.md`, and `regression/manifest-format.md`.
