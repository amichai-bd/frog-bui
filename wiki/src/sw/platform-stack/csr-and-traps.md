# CSR And Trap ABI

FROG provides a small machine-mode CSR API and a synchronous illegal-instruction
trap ABI. Trap-aware images link the public entry/runtime files, log or handle
the fault, advance `mepc`, and return with `mret`.

## Public Files And Build Contract

| Path | Public contract |
| --- | --- |
| `src/sw/include/frog/csr.h` | CSR numbers, illegal cause, inhibit bits, register-form accessors, trap record, and handler declaration. |
| `src/sw/runtime/trap_entry.S` | Assembly entry that preserves caller-clobbered state and calls C. |
| `src/sw/runtime/trap_runtime.c` | Weak default C handler that skips one 32-bit faulting instruction. |
| `src/sw/crt0.S` | Writes the direct `frog_trap_entry` address to `mtvec` before `main`. |

Trap-aware manifests declare `"architecture": "rv32i_zicsr"` and
`"abi": "ilp32"`. Plain RV32I images remain buildable because startup encodes
the `csrw mtvec,t0` instruction directly; without the strong trap entry they
land in a weak safe loop.

## Supported CSR Table

“All six” means `CSRRW`, `CSRRS`, `CSRRC`, `CSRRWI`, `CSRRSI`, and `CSRRCI`.
Read-only means SET/CLEAR with `rs1=x0` or `zimm=0`; any attempted write traps.

| C name / CSR | Address | Reset/read value | Legal operations | Write mask / WARL | Side effect | Illegal-access result |
| --- | --- | --- | --- | --- | --- | --- |
| `FROG_CSR_MVENDORID` / `mvendorid` | `0xf11` | `0` | Read-only | None | Identity | Write traps. |
| `FROG_CSR_MARCHID` / `marchid` | `0xf12` | `1` | Read-only | None | Identity | Write traps. |
| `FROG_CSR_MIMPID` / `mimpid` | `0xf13` | `1` | Read-only | None | Identity | Write traps. |
| `FROG_CSR_MHARTID` / `mhartid` | `0xf14` | `0` | Read-only | None | Identity | Write traps. |
| `FROG_CSR_MISA` / `misa` | `0x301` | `0x40000100` | Read-only | None | Reports RV32I | Write traps. |
| `FROG_CSR_MTVEC` / `mtvec` | `0x305` | `0` | All six | Bits `[31:2]`, direct mode | Trap target | Legal access does not trap. |
| `FROG_CSR_MCOUNTINHIBIT` / `mcountinhibit` | `0x320` | `0` | All six | `0x00000005` | Stops CY/IR counters | Legal access does not trap. |
| `FROG_CSR_MSCRATCH` / `mscratch` | `0x340` | `0` | All six | `0xffffffff` | Software scratch | Legal access does not trap. |
| `FROG_CSR_MEPC` / `mepc` | `0x341` | `0` | All six | Bits `[31:2]` | Fault/return PC | Legal access does not trap. |
| `FROG_CSR_MCAUSE` / `mcause` | `0x342` | `0` | All six | `0xffffffff` | Fault cause (`2`) | Legal access does not trap. |
| `FROG_CSR_MTVAL` / `mtval` | `0x343` | `0` | All six | `0xffffffff` | Fault instruction | Legal access does not trap. |
| `FROG_CSR_MCYCLE` / `mcycle` | `0xb00` | `0` | All six | Low 32 bits | Cycle counter | Legal access does not trap. |
| `FROG_CSR_MCYCLEH` / `mcycleh` | `0xb80` | `0` | All six | High 32 bits | 64-bit rollover | Legal access does not trap. |
| `FROG_CSR_MINSTRET` / `minstret` | `0xb02` | `0` | All six | Low 32 bits | Non-trap retires | Legal access does not trap. |
| `FROG_CSR_MINSTRETH` / `minstreth` | `0xb82` | `0` | All six | High 32 bits | 64-bit rollover | Legal access does not trap. |
| `FROG_CSR_CYCLE` / `cycle` | `0xc00` | `mcycle` view | Read-only | None | Counter alias | Write traps. |
| `FROG_CSR_TIME` / `time` | `0xc01` | `mcycle` view | Read-only | None | Deterministic alias; no timer | Write traps. |
| `FROG_CSR_INSTRET` / `instret` | `0xc02` | `minstret` view | Read-only | None | Counter alias | Write traps. |
| `FROG_CSR_CYCLEH` / `cycleh` | `0xc80` | `mcycleh` view | Read-only | None | Counter alias | Write traps. |
| `FROG_CSR_TIMEH` / `timeh` | `0xc81` | `mcycleh` view | Read-only | None | Deterministic alias; no timer | Write traps. |
| `FROG_CSR_INSTRETH` / `instreth` | `0xc82` | `minstreth` view | Read-only | None | Counter alias | Write traps. |
| `FROG_CSR_LFSR` / `frog_lfsr` | `0x7c0` | `1` | All six | `0xffffffff`; zero write becomes `1` | Advances every non-reset cycle | Legal access does not trap. |

Any unlisted address, unsupported SYSTEM instruction, or write attempt to a
read-only CSR traps as illegal instruction: `mcause=2`, `mepc` is the aligned
fault PC, `mtval` is the exact instruction, and control redirects to aligned
`mtvec`.

## C Accessors

`frog_csr_read(name)` returns the CSR value. `frog_csr_write`, `frog_csr_set`,
and `frog_csr_clear` deliberately force register encodings. This makes normal
call sites predictable and lets executable tests use explicit immediate
assembly when they must prove `CSRRWI`, `CSRRSI`, or `CSRRCI`. SET/CLEAR with a
zero source is read-only. A destination of `x0` still performs a legal CSR
write; it only discards the old value.

## Trap Frame And Handler ABI

`frog_trap_entry` subtracts 64 bytes from `sp` and saves these words:

| Offset | Register | Offset | Register |
| ---: | --- | ---: | --- |
| 0 | `ra` | 32 | `a0` |
| 4 | `t0` | 36 | `a1` |
| 8 | `t1` | 40 | `a2` |
| 12 | `t2` | 44 | `a3` |
| 16 | `t3` | 48 | `a4` |
| 20 | `t4` | 52 | `a5` |
| 24 | `t5` | 56 | `a6` |
| 28 | `t6` | 60 | `a7` |

It then calls:

```c
void frog_trap_handler(uint32_t cause, uint32_t pc, uint32_t value);
```

Arguments are `mcause`, `mepc`, and `mtval`. The handler may inspect or log
them and must choose the return PC by writing `mepc`. The weak default writes
`pc + 4`, which is correct because FROG supports only 32-bit instructions.
After the call, entry restores every saved register and executes `mret`.
There is no nested-trap, interrupt, callee-saved-register, or privilege-stack
contract in this minimal ABI.

## Executable Evidence

`illegal-trap-runtime` first executes all six CSR encodings against `mscratch`,
including zero-source and `rd=x0` behavior. It then triggers three distinct
illegal encodings, records the three `{cause, pc, value}` triples, advances
`mepc`, resumes after each `mret`, writes signature `0x54524150`, and exposes
LEDR value `3` on success.

```text
python tools/build/frog_builder.py -software_image -selector illegal-trap-runtime
python tools/build/frog_builder.py -software_image_sim -selector illegal-trap-runtime
```

If the compiler exists only in WSL, build there first. The Windows simulator
may use `-prebuilt`, or the normal command may fall back only when the native
compiler is absent and the generated manifest, selector/sources, public headers,
linker script, canonical memory map, and artifacts all pass SHA-256
verification.

## Unsupported Privileged Behavior

Interrupts, vectored `mtvec`, user/supervisor modes, PMP, delegation, virtual
memory, debug CSRs, timer delivery, compressed instructions, nested traps, and
exception causes other than illegal instruction are unsupported. Unsupported
instructions are observable illegal traps, never silent NOPs.
