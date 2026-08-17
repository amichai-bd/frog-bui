# CSR

This page defines the CSR module contract for machine CSR state, trap response, counter updates, and CSR read/write legality.

`rv_csr` implements FROG's bounded machine-mode CSR, synchronous exception,
counter, and `mret` value path. Control still decides whether an instruction is
valid, held, flushed, redirected, or retired.

Use this page before implementing or reviewing the related RTL module or subsystem. Focus on the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.

## Purpose And Boundary

`src/rtl/rv_cpu/rv_csr.sv` owns the CSR values and their next-state rules. It
does not decode instructions or create a second control pipeline. In `_Q102H`
it reads or updates CSR state, reports illegal access, captures synchronous
illegal/alignment context, and supplies the direct `mtvec`/`mepc` target.
`rv_ctrl` qualifies redirect/flush/retire/cause, and committed `_Q104H` events update
`minstret`.

## Interface And Timing

| Port group | Contract |
| --- | --- |
| Clock/reset | `clk` and active-high synchronous `rst`. Reset loads `CSR_STATE_RESET_VALUE`. |
| CSR request | `t_csr_req csr_req_Q102H` plus `csr_req_valid_Q102H`. The request is asserted once for an accepted, non-stalled, non-held CSR instruction. |
| Trap request | `t_csr_trap_req csr_trap_req_Q102H` carries qualified illegal/mret/exception flags plus exact fault PC, instruction, selected cause, and exception value. |
| Retire input | `t_retire retire_Q104H` plus `retire_valid_Q104H`; only a valid non-trap event increments `minstret`. |
| Response | `t_csr_resp csr_resp_Q102H` carries the pre-write value, computed write value, trap/cause, redirect flag, and aligned redirect PC. |

The architectural state/next-state pair is `t_csr_state csr_state` and
`t_csr_state next_csr_state`. The two 64-bit counters are assembled from the
low/high state fields as `mcycle`/`next_mcycle` and
`minstret`/`next_minstret`. One `DFF_RST_VAL` macro updates the package-owned
state record; ordinary CSR state does not use direct `always_ff`.

## Supported CSR Table

All numbers and masks below come from `rv_pkg.sv`. “All six” means `CSRRW`,
`CSRRS`, `CSRRC`, `CSRRWI`, `CSRRSI`, and `CSRRCI`. Every legal operation
returns the pre-write value to `rd`; `rd=x0` suppresses only the register write.
For SET/CLEAR, `rs1=x0` or `zimm=0` is a read with no CSR write.

| CSR | Address | Reset/read value | Legal operations | Write mask / WARL rule | Side effect | Illegal-access result |
| --- | --- | --- | --- | --- | --- | --- |
| `mvendorid` | `0xf11` | `0x00000000` | Read-only SET/CLEAR with zero source | Read-only | None | Any write attempt traps. |
| `marchid` | `0xf12` | `0x00000001` | Read-only SET/CLEAR with zero source | Read-only | None | Any write attempt traps. |
| `mimpid` | `0xf13` | `0x00000001` | Read-only SET/CLEAR with zero source | Read-only | None | Any write attempt traps. |
| `mhartid` | `0xf14` | `0x00000000` | Read-only SET/CLEAR with zero source | Read-only | None | Any write attempt traps. |
| `misa` | `0x301` | `0x40000100` (`RV32I`) | Read-only SET/CLEAR with zero source | Read-only | None | Any write attempt traps. |
| `mtvec` | `0x305` | `0x00000000` | All six | Bits `[31:2]`; bits `[1:0]` read as zero, direct mode only | Illegal traps redirect to this aligned address. | None for a legal access. Unsupported vectored mode is coerced to direct alignment. |
| `mcountinhibit` | `0x320` | `0x00000000` | All six | `0x00000005`; CY bit 0 and IR bit 2 only | CY stops `mcycle`; IR stops `minstret`. | None for a legal access; reserved bits read zero. |
| `mscratch` | `0x340` | `0x00000000` | All six | `0xffffffff` | Software scratch only. | None for a legal access. |
| `mepc` | `0x341` | `0x00000000` | All six | Bits `[31:2]`; bits `[1:0]` read as zero | Trap capture writes the fault PC; `mret` redirects here. | None for a legal access. |
| `mcause` | `0x342` | `0x00000000` | All six | `0xffffffff` | Trap writes cause 0 (instruction target), 2 (illegal), 4 (load address), or 6 (store address). | None for a legal access. |
| `mtval` | `0x343` | `0x00000000` | All six | `0xffffffff` | Illegal writes the raw instruction; alignment traps write the bad target/effective address. | None for a legal access. |
| `mcycle` | `0xb00` | `0x00000000` | All six | `0xffffffff` low half | Low half of the 64-bit cycle counter. | None for a legal access. |
| `mcycleh` | `0xb80` | `0x00000000` | All six | `0xffffffff` high half | High half; increments on low-half rollover. | None for a legal access. |
| `minstret` | `0xb02` | `0x00000000` | All six | `0xffffffff` low half | Low half of the 64-bit non-trap commit counter. | None for a legal access. |
| `minstreth` | `0xb82` | `0x00000000` | All six | `0xffffffff` high half | High half; increments on low-half rollover. | None for a legal access. |
| `cycle` | `0xc00` | View of `mcycle` | Read-only SET/CLEAR with zero source | Read-only alias | None beyond observing `mcycle`. | Any write attempt traps. |
| `time` | `0xc01` | View of `mcycle` | Read-only SET/CLEAR with zero source | Read-only deterministic alias | No separate timer exists. | Any write attempt traps. |
| `instret` | `0xc02` | View of `minstret` | Read-only SET/CLEAR with zero source | Read-only alias | None beyond observing `minstret`. | Any write attempt traps. |
| `cycleh` | `0xc80` | View of `mcycleh` | Read-only SET/CLEAR with zero source | Read-only alias | None beyond observing `mcycleh`. | Any write attempt traps. |
| `timeh` | `0xc81` | View of `mcycleh` | Read-only SET/CLEAR with zero source | Read-only deterministic alias | No separate timer exists. | Any write attempt traps. |
| `instreth` | `0xc82` | View of `minstreth` | Read-only SET/CLEAR with zero source | Read-only alias | None beyond observing `minstreth`. | Any write attempt traps. |
| `frog_lfsr` | `0x7c0` | `0x00000001` | All six | `0xffffffff`; a software write of zero is coerced to seed `1` | Advances one LFSR step every non-reset cycle; an accepted write wins that cycle. | None for a legal access. |

An unlisted CSR address is unsupported. Reading it or writing it is an illegal
CSR access. A write attempt to a listed read-only CSR is also illegal. Both
cases use the same illegal-instruction trap result: `mepc=fault_pc` (aligned),
`mcause=2`, `mtval=fault_instruction`, and redirect to aligned `mtvec`.

## Instruction And Trap Semantics

| Operation | New CSR value |
| --- | --- |
| `CSRRW` / `CSRRWI` | Register source or zero-extended five-bit immediate. |
| `CSRRS` / `CSRRSI` | Old value OR source; zero source suppresses the write. |
| `CSRRC` / `CSRRCI` | Old value AND NOT source; zero source suppresses the write. |

Illegal opcode, reserved encoding, unsupported SYSTEM instruction, unsupported
CSR address, and write to a read-only CSR enter cause 2. A taken branch/JAL/JALR
with target bit 1 set enters cause 0; misaligned half/word loads enter cause 4;
misaligned half/word stores enter cause 6. `mepc` receives the faulting
instruction PC. `mtval` receives the raw illegal instruction or bad
target/effective address. Trap capture has priority over an instruction-local
CSR write and faulting register/memory effects are suppressed. `mret` performs
no trap retire and redirects to aligned `mepc`.

Control priority is: reset clears state/valids; acknowledged debug hold prevents
redirect and retire; a load-use stall holds Q102H and prevents redirect/update;
an accepted trap/mret redirect beats branch/jump for that slot and flushes the
younger Q101H instruction. `rv_ctrl` asserts that branch and trap redirects do
not compete.

## Counter Contract

`mcycle` increments every non-reset clock when CY is clear, including pipeline
stall and debug hold. `minstret` increments only for
`retire_valid_Q104H && !retire_Q104H.trap` when IR is clear. Reset clears both;
trap events never increment `minstret`; killed/flushed/held instructions never
create a retire event. Both counters wrap modulo 2^64. An accepted software
write to a counter half wins over automatic increment for that half in that
cycle.

## Assertions And DV Hooks

The module uses `FROG_ASSERT*` for a known request when valid, known/aligned
redirect target, and masked `mcountinhibit`. Control/writeback assertions cover
no redirect during stall, no competing redirects, no retire while held, and no
architectural write without retire.

DV observes only raw instruction words, public requests/responses, and committed
`t_retire`; it does not read private CSR state for architectural prediction.
`tb_csr_smoke.sv` checks values, masks, WARL alignment, illegal access, traps,
`mret`, reset, inhibit, rollover, no-retire stall/debug-hold behavior, and LFSR.
The executable trap runtime checks all six CSR encodings and three illegal
traps. The `illegal-reserved`, `fence-policy`, and `misaligned-policy` programs
add exact cause/value/PC and trap-count evidence with the independent model.

## Known Deferrals

Interrupts, vectored traps, privilege levels other than machine mode, PMP,
delegation, virtual memory, debug CSRs, timer delivery, instruction-access/data
access faults, breakpoint/environment-call-specific causes, and broader
privileged behavior are intentionally outside this bounded module.
