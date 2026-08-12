# RTL Structure Audit

This audit freezes the behavior-preserving structural decisions for Issue #133.
It covers every synthesizable SystemVerilog source under `src/rtl/` and
`src/fpga/` at base commit `a75e0e5caf2d878cc80d41a02ba6821a821634c4`.
The implementation must preserve pipeline depth, latency, reset polarity,
memory-map values, MMIO behavior, external pins, and clock frequencies.

Governing contracts are `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/HAS.md`, the
active MAS files under `wiki/src/rtl/MAS/`, and
`wiki/src/fpga/BKM-fpga.md`. The hosted checker contract is documented in
`wiki/devops/python-builder.md`.

## Audit Method And Baseline

The audit inventories module/package declarations, module instantiations, port
surfaces, package imports, unpacked arrays, `initial`/`always`/`always_ff`
blocks, shared macros, assertions, legacy timing suffixes, and FPGA wrapper
sources. Comments and string literals are excluded before source rules are
classified so examples do not become violations.

| Baseline item | Count | Decision |
| --- | ---: | --- |
| Synthesizable modules | 35 | Keep the hierarchy; no split or merge has ownership, verification, or synthesis evidence. |
| Synthesizable packages | 2 | Keep `rv_pkg` and `uart_ctrl_pkg`; no new package or dependency edge is justified. |
| Wildcard imports | 33 | Remove them from synthesizable modules and qualify public symbols at the use site. |
| Storage owners / unpacked declarations | 6 / 8 | Keep their shapes and port timing; make every unpacked range explicit. |
| Memory power-up `initial` blocks | 4 | Remove from IMEM, DMEM, VGA text RAM, and VGA font RAM; images/initial content are builder/MIF or testbench responsibilities. |
| Other `initial` blocks | 1 | Keep only the divider's elaboration-time parameter guard as a tagged exception. |
| Legacy `_P1`/`_P2` clusters | 3 | Rename PS2, VGA status, and VGA graphics values using the local-stage/CDC convention below. |

The three unresolved PR #113 findings are mandatory Issue #133 inputs:

1. `rv_vga_font_ram.sv` must not initialize storage with `initial`.
2. Its direct clocked RAM processes remain only as a documented dual-clock
   inference exception; ordinary non-RAM state continues to use `DFF_*`.
3. `rv_vga_text_ram.sv` must not initialize storage with `initial`.

Historical review threads are evidence only. Closure requires correcting the
source, MAS, tests, and synthesis contract rather than changing thread state.

## Final Hierarchy And Ownership

The two supported roots are the DE10-Lite system and the standalone UART demo.
Each child appears once below its structural owner; helper reuse is called out
where a module has more than one instance.

```text
frog_cpu_de10_lite_top                         physical integration shell
|-- rv_button_reset_sync (CPU)                reset CDC boundary
|-- frog_de10_25mhz_pll                       clock-wrapper boundary
|   `-- frog_clock_divider                    portable generated-clock helper
|-- rv_button_reset_sync (pixel)              reset CDC boundary
|-- uart_ctrl                                 UART protocol owner
|   |-- uart_ctrl_rx                          serial RX state owner / CDC input
|   |-- uart_ctrl_packet_rx                   request parser state owner
|   `-- uart_ctrl_packet_tx                   response serializer state owner
|       `-- uart_ctrl_tx                      serial TX state owner
|-- rv_uart_debug_ctrl                        debug/halt protocol owner
|-- rv_cpu                                    CPU integration shell
|   |-- rv_if                                 fetch state owner
|   |-- rv_ctrl                               decode and pipeline-control owner
|   |-- rv_dec                                decode datapath transform
|   |   `-- rv_regfile                        architectural register storage
|   |-- rv_exe                                execute datapath transform/state
|   |-- rv_csr                                CSR/trap state owner
|   |-- rv_ma                                 memory-stage transform/state
|   `-- rv_wb                                 writeback/retire transform
`-- rv_memory_subsystem                       platform-memory integration shell
    |-- rv_ls                                 address/region-decode owner
    |-- rv_imem                               instruction storage wrapper
    |-- rv_dmem_ram                           data storage wrapper
    |-- rv_mmio                               MMIO register/address owner + CDC
    |-- ps2_keyboard                          PS2 FIFO/state owner
    |   `-- ps2_keyboard_rx                   PS2 pin CDC/frame owner
    `-- rv_vga_subsystem                      VGA integration shell
        |-- rv_vga_text_mem_wrap              text-port adapter
        |   `-- rv_vga_text_ram               dual-clock text storage
        |-- rv_vga_font_mem_wrap              font-port adapter
        |   `-- rv_vga_font_ram               dual-clock font storage
        |-- rv_vga_sync_gen                   raster state owner
        `-- rv_graphics_engine                pixel-pipeline transform/state + CDC

uart_ctrl_standalone                          standalone physical shell
|-- uart_ctrl                                 UART protocol owner (same hierarchy)
`-- uart_ctrl_cr_mmio                         standalone register state owner
```

`rv_cpu` and `frog_cpu_de10_lite_top` remain integration boundaries. They wire
typed contracts and physical pins but do not reproduce decode, hazard, memory,
UART, PS2, VGA, or application behavior.

## Module File And Instance Decisions

Every file contains one primary package or module matching its file stem.
Normal module ports are named. Instance names use `u_<full_module_name>`; when
one parent contains multiple instances, a role suffix follows the complete
module name, for example `u_rv_button_reset_sync_cpu` and
`u_rv_button_reset_sync_pixel`. Generate blocks use a `gen_` role name.

No module merge or split is approved. Current boundaries correspond to an
integration, protocol, state, storage, CDC, datapath, or FPGA-wrapper owner and
are independently useful for review, simulation, or inference.

## Package Ownership And Dependency Map

Package declarations remain dependency-free. Synthesizable modules consume
public symbols with `package::symbol` qualification; package files do not
import each other.

```text
rv_pkg             uart_ctrl_pkg
  ^                     ^
  |                     |
  +-- CPU/datapath      +-- UART transport/parser/MMIO
  +-- memory/MMIO       +-- standalone UART wrapper
  +-- VGA/PS2           |
  +-- FPGA records      +-- rv_uart_debug_ctrl --+-- rv_pkg
  `-- retire/CSR                              |
                                              `-- frog_cpu_de10_lite_top -- rv_pkg
```

| Public symbol family | Single owner | Consumers / rule |
| --- | --- | --- |
| RV32I widths, opcodes, funct fields, register IDs, CSR IDs/masks, trap causes | `rv_pkg` | CPU RTL and public architectural DV records. |
| Pipeline/control/retire enums and packed records | `rv_pkg` | CPU modules; no DV-only class or test field is added. |
| Memory regions, sizes, MMIO offsets/masks, request/response records and helpers | `rv_pkg` | CPU, platform, VGA, PS2, and FPGA integration. `cfg/memory_map.yaml` remains the address seed. |
| FPGA, VGA, color, PS2 FIFO/status records and helpers | `rv_pkg` | Platform RTL because these are synthesized cross-module contracts. |
| UART SOF/version/opcode/status/state enums, packet constants, records, CRC and legality helpers | `uart_ctrl_pkg` | UART RTL plus the CPU debug bridge and board top. |
| DV classes, monitor observations, reference-model instruction kinds | DV package sources | Never added to either synthesizable package. |

The hosted checker reports every declared package symbol and dependency edge in
JSON. The category table above assigns every public declaration in the two
packages to one owner without mechanically splitting `rv_pkg` or duplicating an
encoding.

## Local Timing And CDC Naming

`_Q100H` through `_Q104H` remain reserved for the architectural CPU pipeline.
Short local pipelines and synchronizers use `_Q1H`, `_Q2H`, and later local
cycle numbers. A metastability stage uses `_meta_Q1H`; its clean consumer stage
uses `_sync_Q2H`. Ordinary next-state values continue to use
`next_<state_name>` plus the applicable stage suffix.

| Boundary | Final form | Clock/reset/hold contract |
| --- | --- | --- |
| PS2 pins | `ps2_*_meta_Q1H`, `ps2_*_sync_Q2H`; retained edge sample at `_Q3H` | CPU `clk`; reset to idle high; no combinational logic between Q1H/Q2H. |
| UART RX | `uart_rx_meta_Q1H`, `uart_rx_sync_Q2H` | UART/CPU `clk`; reset to idle high; no combinational logic between stages. |
| VGA status | `vga_status_meta_Q1H`, `vga_status_sync_Q2H` | Pixel levels sampled into CPU `clk`; reset zero; no pulses cross. |
| VGA color | `text_color_meta_Q1H`, `text_color_sync_Q2H` | CPU register sampled in pixel clock; active color changes only at frame start. |
| VGA pixel pipeline | `glyph_*_Q1H/Q2H`, `sync_*_Q1H/Q2H` | Pixel `clk_25MHz`; two synchronous memory-read cycles. |
| Reset release | Existing `reset_meta`/`rst` names | Async assertion and two-edge synchronous release; MAS-owned FPGA exception. |

Two-flop synchronizers carry `(* ASYNC_REG = "TRUE" *)` on both stages. The
structural checker requires the paired topology and rejects legacy `_P*` names.

## Storage And Register-Array Inventory

| Owner | Shape and ports | Read/write behavior | Initialization/reset/arbitration | Intended FPGA realization |
| --- | --- | --- | --- | --- |
| `rv_imem.imem_rf` | 16K x 32, explicit `[0:FROG_IMEM_SIZE_WORDS-1]`; combinational fetch read plus CPU/debug clocked word port | Fetch read is asynchronous by the fixed Q100H/Q101H contract; data read registers in Q104H; four byte write lanes; same-address read/write follows device inference | No RTL `initial` or array reset. Builder-selected IMEM image/debug load owns contents; only Q104H response resets. CPU/debug arbitration is upstream. | The asynchronous fetch contract may prevent M9K inference; Quartus must report the actual logic/MLAB/M9K cost and the exception is accepted only with that evidence. |
| `rv_dmem_ram.dmem_rf` | 16K x 32, explicit `[0:FROG_DMEM_SIZE_WORDS-1]`; one clocked word port | Registered Q104H read and four byte writes; same-clock read-during-write is device/inference defined and not architecturally consumed as a deterministic collision | No RTL `initial` or array reset. Builder DMEM image/debug/software stores own contents; response resets. CPU/debug arbitration is upstream. | M9K block memory, subject to Quartus inference evidence. |
| `rv_vga_text_ram.text_mem` | 4096 x 8, explicit byte range; CPU 32-bit/byte-enable port plus pixel byte-read port on another clock | CPU Q104H read holds when not ready; pixel read is synchronous; cross-domain same-byte collision is device-defined | No RTL `initial` or storage reset. Builder VGA-text MIF/testbench writes own contents; only port outputs reset. | True/simple dual-port M9K memory, subject to Quartus evidence. |
| `rv_vga_font_ram.font_mem` | 4096 x 8, explicit byte range; CPU 32-bit/byte-enable port plus pixel byte-read port on another clock | Same contract as text RAM | No RTL `initial` or storage reset. Builder VGA-font MIF/testbench writes own contents; only port outputs reset. | True/simple dual-port M9K memory, subject to Quartus evidence. |
| `rv_regfile.rf` | 32 x RV_XLEN, explicit `[0:RV_REG_COUNT-1]`; two asynchronous reads, one Q104H write | x0 returns zero; same-cycle Q104H-to-Q101H bypass wins; back-to-back writes update in order | Deterministic synchronous reset through `DFF_MEM_RST`; no external arbitration | Registers/ALMs (not block RAM) because two asynchronous reads and full architectural reset are intentional. |
| `ps2_keyboard.fifo_mem` | 8 x `t_ps2_fifo_entry`, explicit `[0:PS2_FIFO_DEPTH-1]`; one CPU-clock state array and combinational oldest-entry read | A pop advances the read pointer; a receive writes the selected slot; a simultaneous full-FIFO pop/receive keeps the count full and accepts the replacement entry. No byte lanes. | `DFF_MEM_RST` resets and clear-FIFO zeroes the physical contents; `next_fifo_mem` is combinational next-state workspace, not a second resource. Pop/clear/receive arbitration is owned by `ps2_keyboard`. | Registers/ALMs (small resettable FIFO), not block RAM. |

Static checks require each depth to be positive and a power of two where index
slicing assumes it, `$clog2(depth)` to match the declared index width, and the
byte/word relationship to remain four for 32-bit memories. The PS/2 FIFO check
also requires its pointer width to derive from `PS2_FIFO_DEPTH`, its configured
depth to fit the declared count width, explicit storage ranges, and declared
read/write indexing.

## Modules With Twelve Or More Ports

Port count alone does not justify a new record. The audit records the decision
for every current module at or above the threshold.

| Module | Ports | Decision |
| --- | ---: | --- |
| `frog_cpu_de10_lite_top` | 19 | Keep scalar physical pins/clocks; typed records remain below the board boundary. |
| `uart_ctrl_cr_mmio` | 15 | Keep typed request/response plus independent board fields and diagnostic counters; they are not one transaction payload. |
| `uart_ctrl` | 12 | Existing typed MMIO/debug records are the protocol boundaries; pins, ready, and counters remain scalars. |
| `uart_ctrl_standalone` | 12 | Keep physical/demo pins scalar. |
| `rv_cpu` | 14 | Existing memory request and retire records are typed; clock/reset/debug and narrow valid/ready handshakes remain scalar. |
| `rv_wb` | 13 | `t_wb_ctrl`, `t_csr_trace`, `t_wb2rf_req`, and `t_retire` already own the versioned boundaries; remaining inputs are same-stage datapath values. |
| `rv_memory_subsystem` | 18 | Existing core/debug/FPGA/VGA records express protocols; two clock/reset domains and narrow handshakes stay scalar. |
| `rv_ma` | 19 | `t_ma_ctrl`, `t_csr_trace`, and `t_core2mem_req` own protocols; point-to-point staged datapath values stay explicit to preserve stage visibility. |
| `rv_ls` | 17 | Core response and every region request are typed; ready/valid and region read words remain narrow timing signals. |
| `rv_dec` | 12 | Control/writeback records are typed; PC/instruction/register operands remain explicit datapath outputs. |
| `rv_exe` | 23 | Control and CSR boundaries are typed; explicit operand/forward/result ports make stage ownership reviewable. |
| `rv_ctrl` | 15 | All multi-field control outputs are typed; instruction/branch/CSR feedback and valid/debug terms remain narrow inputs. |
| `rv_mmio` | 12 | Requests, FPGA, VGA, PS2, and register state are typed; clock/reset/ready/pop remain narrow controls. |
| `rv_vga_text_ram` | 13 | Keep primitive inferred-RAM clocks, address, enables, lanes, and data scalar. |
| `rv_vga_font_ram` | 13 | Same primitive inferred-RAM decision as text RAM. |
| `rv_vga_subsystem` | 12 | Memory requests and VGA outputs/status are typed; dual-domain clocks/resets and read words remain explicit. |
| `rv_graphics_engine` | 13 | VGA records are typed; RAM byte ports, coordinates, clock/reset, and color register are primitive/local signals. |

No public interface or latency changes are approved by these decisions.

## Sequential Macro And Exception Inventory

Ordinary state uses `DFF`, `DFF_RST*`, `DFF_EN*`, or `DFF_MEM*`. A direct
sequential block is legal only with a source comment beginning
`FROG_RTL_EXCEPTION:` and a matching MAS/audit row.

| Module | Direct block | Accepted reason |
| --- | --- | --- |
| `rv_imem` | CPU/debug memory port | Preserves inferred storage with byte writes and registered response while fetch remains combinational. |
| `rv_dmem_ram` | memory port | Preserves block-memory inference with byte writes and registered response. |
| `rv_vga_text_ram` | CPU port; pixel port | Two-clock inferred RAM template. Both output registers are part of the RAM ports. |
| `rv_vga_font_ram` | CPU port; pixel port | Same two-clock inferred RAM template; this is the justified PR #113 macro exception. |
| `ps2_keyboard_rx` | pin synchronizer | Metastability containment; no logic between meta/sync stages. Retained edge history uses a macro. |
| `uart_ctrl_rx` | pin synchronizer | Metastability containment; protocol state uses macros. |
| `rv_mmio` | VGA-status synchronizer | Pixel-domain levels cross to CPU domain; MMIO state uses macros. |
| `rv_graphics_engine` | color synchronizer | Stable CPU color bus crosses to pixel domain and is frame-latched; pixel pipeline state uses macros. |
| `rv_button_reset_sync` | async-reset synchronizer | Async assertion is in the sensitivity list by board contract. |
| `frog_clock_divider` | generated-clock state | Async reset and generated-clock state are outside same-domain macro semantics. |
| `frog_de10_25mhz_pll` | portable lock state | Async reset and clock-wrapper qualification are FPGA-wrapper behavior. |
| `frog_clock_divider` | elaboration `initial` | Static invalid-parameter guard only; no architectural or storage initialization. |

Large inferred memories never use `DFF_MEM_RST`; only their response registers
reset. No other direct sequential or `initial` block is accepted.

## Assertion Closure

The shared SVA macros remain the single assertion vocabulary. The table maps
every MAS expectation to implemented assertions, executable checks, or an
explicit N/A rationale. ModelSim ASE compilation alone is never counted as
assertion execution.

| Module group | Shared assertion closure | Executable closure / N/A |
| --- | --- | --- |
| `rv_if`, `rv_dec`, `rv_exe`, `rv_ma`, `rv_wb`, `rv_ctrl` | Known, alignment, hold/stability, request legality, redirect exclusion, x0/writeback, and retire legality assertions exist. | RV32I/CSR smoke plus the independent retire model exercise the safety-critical behavior. |
| `rv_regfile` | Address known, x0 zero, and no-x0-bypass assertions. | Focused register-file test must cover every address, dual reads, collision/bypass, back-to-back writes, reset, x0 suppression, and X-address non-mutation. |
| `rv_csr` | Valid-request known, redirect known/aligned, and masked state. | CSR component and illegal-trap runtime tests cover legality, redirects, counters, and recovery. |
| `rv_imem`, `rv_dmem_ram`, VGA RAMs/wrappers | Address range, request known, and write-lane legality. | Memory/VGA/SoC tests cover byte writes, top address, hold, and stable-data behavior; Quartus closes resource inference. |
| `rv_ls`, `rv_mmio`, `rv_memory_subsystem` | Region exclusivity, response known/stable, read-only behavior, collision exclusion, and output known. | MMIO, PS2, VGA, RV32I, and SoC tests mirror the critical properties. |
| `ps2_keyboard_rx`, `ps2_keyboard` | Bit/count range, valid completion, FIFO status consistency, and known status. | PS2 smoke covers frame, FIFO, pop/receive, clear, disable, and overflow priorities. |
| UART RX/TX/parser/controller/debug/MMIO | Counter/index ranges, known valid/ready/response, request stability, mutual exclusion, halt and one-cycle issue. | UART debug smoke covers packet errors, request/response, halt, memory, and reset-PC behavior. Standalone/packet TX integration has no independent state expectation beyond child checks. |
| VGA sync/graphics/subsystem | Counter/address ranges and known outputs/status. | VGA smoke first populates all text/font locations from the testbench, then covers programmed storage, font byte lanes, pixels, a full known-output scan, timing, blanking, and synchronized status. |
| FPGA wrapper helpers/top | No normal project SVA is required for async reset sensitivity, generated clock state, or physical integration wiring. | Hosted structural checks cover ports, instances, constraints, synchronizer attributes, and exception tags; Quartus timing/resource reports close hardware behavior. |

Stable assertion names retain module/subject/property meaning. Directed failure
messages must include the checked event or cycle and expected/observed values.

## Automated Enforcement Contract

`tools/ci_check/rtl_structure_check.py` is the hosted-safe enforcement point.
It reports repository-relative file, one-based line, rule identifier, message,
and remediation in text and stable JSON. Positive and negative fixtures cover:

- wildcard imports;
- legacy `_P*` and D-based next-state names;
- module/file mismatch and multiple primary modules;
- shortened module instances and positional port connections;
- undocumented direct `initial`/`always`/`always_ff` blocks;
- implicit/mixed unpacked array ranges;
- numeric/unnamed generate blocks; and
- implemented modules missing from the ledger or active MAS set.

The checker uses a lexical mask for comments and strings plus balanced-token
handling for module instantiations. It does not compare exact formatting or a
golden source snapshot. `-rtl_compile` invokes it on every run; JSON output
embeds the checker report.

## Behavior-Preservation Table

| Boundary | Before | After |
| --- | --- | --- |
| CPU stages | Q100H fetch through Q104H retire | Unchanged. |
| IMEM fetch | Combinational read into Q101H | Unchanged; only initialization/declaration policy changes. |
| Data-side memories | Q103H request, registered Q104H response, ready hold | Unchanged. |
| VGA scanout | Two synchronous byte reads at 25 MHz | Unchanged; local stage names become explicit. |
| Register file | Two async Q101H reads, Q104H write/bypass | Unchanged. |
| Reset | Existing active-high domain resets and board async assertion | Unchanged. Large memory contents are no longer falsely reset/initialized by RTL. |
| MMIO/address map | Existing package/config values and side effects | Unchanged. |
| FPGA pins/clocks | Existing DE10-Lite ports, 50/25 MHz domains | Unchanged. |

## Validation And Residual Evidence

Portable closure requires structural-check unit fixtures, builder/config unit
tests, `-rtl_compile`, `-dv_compile`, relevant dry-runs, wiki validation, and
`git diff --check`. Simulator closure requires RTL/DV simulator compile,
register-file/VGA/PS2/UART/CSR/RV32I smoke, and level0/level1 regression on a
ModelSim/Questa-capable runner.

Quartus synthesis and full compile are not implemented on the Issue #133 base:
the builder still marks the Issue #32 targets planned. Issue #133 must retain a
review-visible blocker until builder-owned synthesis/full-compile reports prove
the storage realization and show no unintended timing/resource regression.
Dry-run target resolution is contract evidence only and must not be described
as synthesis evidence.

Generated simulator libraries/logs, Quartus databases/reports, MIF/SOF files,
and audit scratch output remain ignored under `workdir/` or retained as CI
artifacts; they are not source.

## DV Wildcard-Import Boundary

The audit found fourteen `rv_pkg::*`/`uart_ctrl_pkg::*` imports in DV-only
packages, interfaces, monitors, checkers, and test tops. They are deliberately
outside the synthesizable source roots checked by `rtl_structure_check.py`:
they provide compact testbench scope and do not create a hardware dependency.
The checker rejects every wildcard import under `src/rtl/` and `src/fpga/`;
new synthesizable code must use explicit qualification. A future DV-only import
policy may tighten these fourteen sites separately without changing this RTL
structural closure.
