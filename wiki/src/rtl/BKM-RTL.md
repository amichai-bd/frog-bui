# RTL Best Known Methodology

## TLDR

This page defines the RTL philosophy and implementation style expected by FROG workshop issues.

Use this page when working on RTL architecture, packages, pipeline behavior, shared macros, or module contracts. The main thing to notice is how typed package ownership, staged naming, assertions, and retire/trace visibility keep the CPU reviewable.

Purpose: define the RTL philosophy and implementation style expected by FROG workshop issues.

## Philosophy

RTL should be readable as a typed microarchitecture, not as disconnected local
constants and ad hoc sequential blocks. Shared architectural intent belongs in
common packages and macros. Modules should focus on behavior, dataflow, and
interfaces.

The workshop specs are broken into `HAS.md`, grouped `MAS_*.md` files, and this
BKM so future issues can evolve architecture, module contracts, and coding style
together.

## Authority And Reference Provenance

This file is the single authoritative source for project-wide RTL coding style
and signal naming. `wiki/src/rtl/HAS.md` owns architectural timing and subsystem
boundaries. Files under `wiki/src/rtl/MAS/` own module-specific behavior,
interfaces, state, and verification hooks. Repo-local skills, examples, DV,
integration code, and CI point here instead of defining a competing general
style.

Issue #87 derived the compatible style rules from `kereng1/FROG` branch `main`
at commit `1e3ed34182ceec8953f8a8ca4d8227238c0f705f`, limited to these files:

```text
source/cpu/rv_cpu.sv
source/cpu/rv_ctrl.sv
source/cpu/rv_decode.sv
source/cpu/rv_dmem_wrap.sv
source/cpu/rv_exe.sv
source/cpu/rv_if.sv
source/cpu/rv_ma.sv
source/cpu/rv_mem_wrap.sv
source/cpu/rv_wb.sv
```

That repository is style evidence only. Do not copy its logic, architecture,
implementation, or comments. A reference name is adopted only when it describes
the same role and timing in this repository. Current FROG behavior, types,
resets, assertions, and architecture remain authoritative.

## Single Source Of Truth

| Rule | Expected Implementation |
| --- | --- |
| Shared constants live in packages | Put ISA constants, memory-map constants, CSR constants, widths, reset values, and shared parameters in `src/rtl/rv_cpu/rv_pkg.sv`. |
| Shared types live in packages | Put structs and enums such as `t_fpga_inputs`, `t_vga_outputs`, `t_mmio_access`, control records, CSR records, and trace/retirement records in `rv_pkg.sv`. |
| Do not duplicate encodings locally | Avoid repeated opcode, ALU, immediate, CSR, MMIO, or memory-map localparams across modules once the package owns them. |
| Functions are shared when behavior is shared | Helpers such as MMIO word merge/read behavior belong in package functions when multiple blocks need the same contract. |

## Sequential Logic Style

Ordinary flops should use macros from `src/rtl/common/macros.svh` instead of
writing direct `always_ff` and nonblocking assignments in every module.

| Macro Pattern | Intended Use |
| --- | --- |
| `DFF` | Plain state flop. |
| `DFF_RST` | Reset-to-zero state flop. |
| `DFF_RST_VAL` | Reset-to-explicit-value state flop. |
| `DFF_EN` | Enable-controlled flop. |
| `DFF_RST_EN` | Reset plus enable flop. |
| `DFF_MEM` / `DFF_MEM_RST` | Array/register memory state patterns. |

The goal is not to hide RTL behavior from review. The goal is to make ordinary
sequential intent uniform so reviewers can focus on next-state logic, reset
policy, interfaces, and protocol behavior.

Direct `always_ff` is acceptable only when the behavior is deliberately outside
the normal macro contract, such as vendor primitives, CDC synchronizers,
special memory inference, or another documented exception.

## Macro And Assertion Policy

`src/rtl/common/macros.svh` owns common include guards, sequential macros, and
assertion macros. Compile-time conditionals should be centralized there when
possible. Avoid scattering `ifdef`/`ifndef` logic through normal RTL module
bodies.

Assertions should use the shared macros:

| Macro Pattern | Intended Use |
| --- | --- |
| `FROG_ASSERT` | Clocked assertion disabled by reset. |
| `FROG_ASSERT_NO_RST` | Clocked assertion without reset disable. |
| `FROG_ASSERT_NEVER` | Illegal-condition assertion. |
| `FROG_ASSERT_KNOWN` | Unknown/X checking. |
| `FROG_ASSERT_STABLE_WHEN` | Stability while held or stalled. |

Current CPU modules use these shared assertion macros. Each owning MAS names the
protocol, range, known-value, and stability properties expected as later modules
are implemented.

`macros.svh` must keep the include guard `FROG_MACROS_SVH`. Ordinary RTL may
include it directly, and package files should remain independent of the macro
file unless a module body needs the macro vocabulary.

## Mandatory Naming Convention

RTL names make role, ownership, and timing explicit. The following rules are
mandatory unless the owning MAS documents a hardware-driven exception.

### Files, Modules, Instances, And Generate Blocks

| Item | Required Form | Example |
| --- | --- | --- |
| RTL file and module | Lower snake case; one primary module whose name matches the file stem. CPU modules use the established `rv_` prefix. | `rv_decode.sv` / `module rv_decode` |
| Package | Lower snake case ending in `_pkg`; shared CPU package remains `rv_pkg`. | `package rv_pkg` |
| Module instance | `u_<full_module_name>`. Do not shorten away the module owner. | `rv_exe u_rv_exe` |
| Generate block | Lower snake case with `gen_` prefix and a role, not a number alone. | `gen_next_rf` |

### Identifier Forms

| Item | Required Form | Example |
| --- | --- | --- |
| Signals and ports | Lower snake case, followed by a stage suffix when timed. | `branch_target_Q102H` |
| Package types | Lower snake case with `t_` prefix; the type describes payload or control ownership, not an instance stage. | `t_decode_ctrl`, `t_exe_payload` |
| Parameters and localparams | Upper snake case; shared architectural values live in `rv_pkg.sv`. | `RV_RESET_PC`, `PC_INCREMENT` |
| Enum literals and encodings | Upper snake case with a role prefix. Preserve every explicit value. | `ALU_ADD`, `PC_SEL_BRANCH` |
| Functions | Lower snake case describing the transformation; add a stage suffix only when the function contract itself is stage-specific. | `build_immediate` |
| Assertions | Lower snake case naming block, subject, and property. | `regfile_x0_zero` |

Do not add `_i`/`_o` direction suffixes to normal module ports. Direction is
visible in the declaration; the name describes the signal. Use `ctrl` for a
module's typed control input when there is only one. Use role-qualified names
such as `if_ctrl`, `exe_ctrl_Q102H`, or `csr_resp_Q102H` when ownership or stage
would otherwise be ambiguous.

### Pipeline Timing Suffixes

| Suffix | Exact Meaning |
| --- | --- |
| `_Q100H` | Fetch-side or earliest pipeline stage. |
| `_Q101H` | Decode-stage value. |
| `_Q102H` | Execute/control-decision-stage value. |
| `_Q103H` | Memory-access-stage value. |
| `_Q104H` | Writeback/retirement-stage value. |

The suffix identifies the stage where the value is valid, not the module that
produced it. It advances only when the value crosses the corresponding register
boundary. For example, ``DFF(signal_Q102H, signal_Q101H, clk)`` preserves one
logical value across the decode-to-execute boundary.

Static configuration, clocks, resets, asynchronous external pins, and
architectural storage spanning stages (for example the register file `rf`) are
unstaged. A relationship spanning two stages carries both suffixes in
source-then-consumer order, for example `hazard_reg1_Q102H_Q103H`. Do not invent
another stage vocabulary or omit the underscore before `Q`.

### State And Next-State Names

Registered state uses its role and stage directly. The combinational value that
feeds that same state uses `next_<signal_name>_QXXXH`:

```systemverilog
logic [RV_ADDR_W-1:0] pc_Q100H;
logic [RV_ADDR_W-1:0] next_pc_Q100H;

`DFF_RST_VAL(pc_Q100H, next_pc_Q100H, clk, rst, RV_RESET_PC)
```

Reserve `next_` for a real candidate state input. Name earlier mux/intermediate
results by their role, such as `selected_pc_Q100H`. D-based signal forms such as
`pc_D100H`, `signal_DXXXH`, `signal_D`, and `signal_d` are prohibited. `D` in a
shared macro definition is only a formal argument.

### Control And Datapath Vocabulary

| Role | Required Vocabulary |
| --- | --- |
| Valid/ready | `<payload>_valid_QXXXH` and `ready_QXXXH`; valid means payload presence, ready means acceptance/advance permission. |
| Enable/hold | `<role>_en_QXXXH` for enables; use a positive role condition and document a non-obvious hold condition. |
| Stall/flush/kill | `stall_QXXXH`, `flush_QXXXH`, and `kill_QXXXH`; do not interchange their timing meanings. |
| Redirect | `<cause>_redirect_QXXXH`, `redirect_pc_QXXXH`, or the established branch/trap-specific name. |
| Hazard/forwarding | `hazard_reg1_QSRC_QPRODUCER` / `hazard_reg2_...`; forwarded values retain `reg_data1/2` vocabulary. |
| Mux select | `sel_<selected_role>_QXXXH` in control and a role name such as `selected_pc_QXXXH` for the mux result. |
| ALU | `alu_in1_QXXXH`, `alu_in2_QXXXH`, `alu_out_QXXXH`, and `alu_op_QXXXH`. |
| Instruction memory | `imem_` for the memory-facing request/response; `instruction_QXXXH` and `pc_QXXXH` inside the CPU pipeline. |
| Data memory | `dmem_rd_data`, `dmem_wr_data`, `dmem_rd_en`, `dmem_wr_en`, and `dmem_byte_en`. |
| Register file | `reg_src1/2` for encoded source indexes, `reg_data1/2` for operand values, `reg_dst` for the post-decode destination, `reg_write_en` for write qualification, and `rf` for architectural storage. |
| Branch/jump | `branch_cond_met`, `branch_target`, and explicit `is_jalr`/select names; do not rename a condition as a taken/redirect decision. |
| CSR/trap/debug | `csr_req/resp`, `csr_rd_data`, `csr_wr_data`, `trap`, `trap_cause`, `debug_halt_req/ack`, and `debug_pc_rst`. |

Package struct fields follow the same vocabulary. Keep instruction encoding
fields `rs1`, `rs2`, and `rd` inside decode records; translate them to
`reg_src1/2` and `reg_dst` when they become staged datapath/control signals.

## Mandatory Layout And Formatting

Substantial modules use this order when the section exists: concise ownership
header, includes/imports, module/ports, parameters and internal signals, helper
functions, combinational logic, submodule instances, sequential/pipeline
registers, assertions, then `endmodule`. Do not add empty sections.

- Indent module contents by four spaces. Do not use tabs.
- Declare inputs before outputs and separate logical port groups with blank
  lines. Align compact declaration groups when it improves scanning.
- Use named module-port connections, one per line, in the form
  `.port_name (signal_name)`. Positional connections are prohibited for normal
  RTL modules.
- Keep a simple continuous assignment on one line when readable. For a wrapped
  expression, indent continuation lines under the expression rather than
  introducing a new operation or changing precedence.
- Place one sequential macro invocation per line. Preserve the macro's argument
  order and do not add a trailing semicolon to macros that expand to a complete
  statement.
- Use the shared `FROG_ASSERT*` macros. Never change an assertion expression,
  disable condition, clock, or timing merely to reformat it.

Format multi-line priority muxes so every condition remains adjacent to its
question mark and every value remains adjacent to its colon:

```systemverilog
assign post_reg_data2_Q102H = hazard_reg2_Q102H_Q103H ? wb_data_Q103H :
                              hazard_reg2_Q102H_Q104H ? wb_data_Q104H :
                                                       reg_data2_Q102H;
```

Never reorder ternary arms, conditions, operands, or parentheses during a style
change.

## Commenting And Section Headers

Comments explain architectural intent, stage alignment, ownership, protocol
behavior, or a non-obvious condition. Do not restate an assignment, narrate
syntax, retain TODO-like rename notes, or copy comments from a reference
repository. A nontrivial CPU module may start with a short title and numbered
responsibilities. Internal module sections use the established compact divider:

```systemverilog
//----------------------------------------------------------
// Pipeline registers
//----------------------------------------------------------
```

Long banner art and repeated line-by-line comments are recommendations against,
not functional errors. Clear intent takes priority over visual decoration.

## Recommendations

- Keep lines near 100 characters when doing so does not obscure a typed name or
  split a simple expression awkwardly.
- Prefer package records for coherent pipeline, memory, debug, FPGA, and retire
  payloads; keep clocks, resets, primitive-memory signals, and narrow controls
  scalar when the owning MAS calls for them.
- Prefer a small role-specific helper function for repeated case logic, but do
  not rewrite an existing expression or procedural block solely for style.
- Keep already-consistent public interfaces stable unless a rename removes a
  real project-wide conflict and every producer/consumer changes together.

## Automated Enforcement

The builder-owned hosted check is:

```text
python tools/build/frog_builder.py -rtl_compile
```

It enforces the portable subset of this convention across `src/rtl/rv_cpu/*.sv`:
file/module agreement, full `u_<module>` instance names, legal `_Q100H` through
`_Q104H` stage suffixes, rejection of D-based state names and known legacy CPU
identifiers, and tab-free indentation. `.github/workflows/ci.yml` runs this
command for pull requests and `main` pushes.

This text-level gate supplements, but does not replace, simulator parsing,
package/module compilation, elaboration, assertions, tests, semantic-diff
review, or module-specific HAS/MAS verification requirements.

## Committed Retire And DV Trace Contract

The CPU RTL must provide a clean architectural retire/trace contract for DV.
This is a source-level feature, not only a testbench convention.

| Rule | Expected RTL Behavior |
| --- | --- |
| Package-owned trace type | Retire records, instruction fields, register writeback fields, memory effects, and trap fields belong in `rv_pkg.sv` or another justified shared package. |
| Commit-only valid | `retire_valid` is asserted only for an instruction that completed and was not speculative, flushed, reset, debug-held, or killed before architectural commit. |
| Stable event fields | When `retire_valid` is asserted, PC, instruction, register writeback, memory/MMIO effect, and trap/exception fields reflect the committed instruction. |
| Pipeline naming | Retire signals use the writeback/retirement stage suffix, typically `_Q104H`, unless the HAS/MAS defines a different stage. |
| No private timing dependence | DV should not need private forwarding, stall, or bubble timing to compare CPU correctness. |

The reference model and scoreboard consume this committed event stream. If an
RTL issue changes branch, trap, debug, stall, or writeback behavior, it must
also preserve or update the retire contract in the affected HAS/MAS/DV specs.

## Structural Expectations

| Area | Expected Style |
| --- | --- |
| CPU top | Keep `rv_cpu.sv` as the integration boundary. |
| Datapath | Keep fetch/decode/execute/memory/writeback behavior reviewable through grouped datapath contracts. |
| Control | Keep decode, stall, flush, hazard, trap, and redirect policy centralized enough to reason about. |
| Memory subsystem | Treat IMEM, DMEM, MMIO, UART/debug, and VGA-visible memory as one memory-map contract. |
| VGA | VGA scanout/display behavior has its own MAS, while VGA text/font memory is also referenced by the memory subsystem MAS. |
| UART/PS2 | Use grouped subsystem MAS files rather than one spec per helper module. |

The portable source-contract gate and optional local simulator compile are
defined in [Automated Enforcement](#automated-enforcement) and
`wiki/devops/python-builder.md`; do not introduce another RTL validation
entrypoint.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Local duplicate constants | Breaks the package as single source of truth. |
| Ad hoc `always_ff` everywhere | Makes reset/enable/state behavior inconsistent and harder to review. |
| `ifdef` logic inside normal RTL flow | Spreads build modes through implementation instead of centralizing policy. |
| Untyped bundles | Loses intent that should be captured by packed structs/enums. |
| Unstaged signal names | Makes pipeline timing and scoreboard/debug interpretation ambiguous. |
| D-based next-state names | Confuses a macro formal argument with the stage convention; use `next_signal_name_QXXXH`. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/rtl/BKM-RTL.md` | This file: RTL philosophy, macros, naming, and assertions. |
| `wiki/src/rtl/HAS.md` | High-level RTL architecture specification. |
| `wiki/src/rtl/MAS/BKM-MAS.md` | MAS authoring methodology and required module sections. |
| `wiki/src/rtl/MAS/module-interface-ledger.md` | Initial ledger for planned RTL module groups and MAS ownership. |
| `wiki/src/rtl/MAS/` | Module architecture specs grouped by subsystem. |
| `src/rtl/common/` | Shared packages and `macros.svh`. |
| `src/rtl/rv_cpu/` | CPU RTL implementation. |
| `src/rtl/uart_ctrl/` | UART/debug RTL implementation. |
| `src/rtl/ps2_keyboard/` | PS2/input RTL implementation. |

Package ownership, sequential macros, and pipeline stage suffixes (`_Q100H`
through `_Q104H`) are part of this BKM. MAS authoring methodology lives in
`wiki/src/rtl/MAS/BKM-MAS.md`.

## How Issues Should Reference This BKM

Name `wiki/src/rtl/BKM-RTL.md` for any RTL implementation or review issue.
Also name the concrete HAS/MAS paths being filled or validated,
such as `wiki/src/rtl/MAS/MAS_rv_cpu.md`. Use
`wiki/src/rtl/MAS/module-interface-ledger.md` before defining new module
contracts.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Package ownership | New shared constants/types/functions are in `rv_pkg.sv` or another justified package. |
| Macro use | Ordinary sequential state uses `macros.svh` macros. |
| Assertions | Important protocol/range/control assumptions are checked through shared assertion macros. |
| Naming | Stage suffixes and signal ownership are clear; same-stage combinational next-state values use `next_signal_name_QXXXH` and never D-based forms. |
| Spec alignment | HAS/MAS files evolve with RTL changes in the same workshop issue. |
