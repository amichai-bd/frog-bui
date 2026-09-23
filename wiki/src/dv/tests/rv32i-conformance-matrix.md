# RV32I Conformance Matrix

This matrix is the auditable architectural claim for the FROG CPU. A row is
supported only when a readable repository-owned program executes it through
the CPU and the independent raw-instruction model compares every committed
effect. Decode source or compilation alone is not conformance evidence.

## Architectural Claim

FROG implements the RV32I integer compute, control-flow, and naturally aligned
load/store instructions listed below. It also implements the bounded machine
CSR and illegal/misalignment trap subset in
`wiki/src/rtl/MAS/MAS_rv_csr.md`.

- RV32I `FENCE` and Zifencei `FENCE.I` are instruction-specific no-ops for
  the current in-order, cacheless, single-hart memory system. Each accepted
  encoding retires exactly once with no register, memory, explicit-CSR, or
  control-flow effect beyond the sequential PC; normal `mcycle` and
  `minstret` progression still occurs.
- A taken branch, `JAL`, or `JALR` target that is not four-byte aligned traps
  with `mcause=0`, `mepc=<control instruction PC>`, and `mtval=<target>`.
- Misaligned `LH`/`LHU`/`LW` trap with `mcause=4`; misaligned `SH`/`SW` trap
  with `mcause=6`. In both cases `mepc` is the faulting instruction PC,
  `mtval` is the effective address, and no register or memory effect occurs.
  Byte accesses are naturally aligned at every address.
- Reserved encodings, unsupported opcodes, `ECALL`, `EBREAK`, unsupported
  SYSTEM operations, unsupported CSR addresses, and writes to read-only CSRs
  use the existing illegal-instruction trap: `mcause=2`, fault PC in `mepc`,
  and the raw instruction in `mtval`.
- RISC-V M/A/F/D/C/V, interrupts, other privilege modes, caches, virtual
  memory, PMP, atomics, and formal proof are not claimed.

`cfg/memory_map.yaml` remains the address source of truth. Conformance programs
reference linker symbols and shared suite defaults; they do not embed a second
memory map or toolchain configuration.

## Encoding And Executable Evidence

All rows use the `retire-reference-model` oracle. Unless a row says otherwise,
the compared fields are PC, raw instruction, register-write enable/index/data,
memory valid/write/address/data/byte-enable, CSR valid/write/address/pre/new
values, trap flag, and trap cause. A program completes only by writing its
descriptor-declared DMEM signature; a timeout or any mismatch fails.

| Instruction(s) | Legal encoding contract | Executable test | Level | Boundary evidence | Residual risk |
| --- | --- | --- | --- | --- | --- |
| `LUI` | opcode `0110111`; all `rd` and U-immediates | `upper-immediates` | level0 | zero/high-bit immediates and `rd=x0` | No randomized immediate sweep. |
| `AUIPC` | opcode `0010111`; all `rd` and U-immediates | `upper-immediates` | level0 | PC-relative zero, positive/high-bit values, `rd=x0` | Linker relocation behavior is toolchain evidence, not an ISA proof. |
| `JAL` | opcode `1101111`; even J-immediate; taken target must be 4-byte aligned | `branch-jump`, `misaligned-policy` | level0/level2 | forward/backward direction, link value, `rd=x0`, wrong-path kill, target `+2` trap | No full 21-bit exhaustive sweep. |
| `JALR` | opcode `1100111`, `funct3=000`; bit 0 of sum is cleared and final target must be 4-byte aligned | `branch-jump`, `illegal-reserved`, `misaligned-policy` | level0/level1/level2 | link, odd source bit clearing, `rd=x0`, invalid `funct3`, target bit 1 trap | No exhaustive base/immediate cross-product. |
| `BEQ`, `BNE` | branch opcode, `funct3=000/001`; taken target 4-byte aligned | `branch-jump`, `wrong-path`, `misaligned-policy` | level0/level1/level2 | taken/not-taken, forward/backward, x0, wrong-path store/illegal suppression, target `+2` trap | No randomized branch-distance sweep. |
| `BLT`, `BGE` | branch opcode, `funct3=100/101` | `branch-jump` | level0 | signed min/max and both outcomes | Directed boundaries only. |
| `BLTU`, `BGEU` | branch opcode, `funct3=110/111` | `branch-jump` | level0 | unsigned high-bit comparisons and both outcomes | Directed boundaries only. |
| `ADDI` | I-ALU opcode, `funct3=000` | `i-type`, `hazards` | level0 | 0, 1, -1, -2048, +2047, x0 source/destination, producer distances | No exhaustive 12-bit sweep. |
| `SLTI`, `SLTIU` | I-ALU opcode, `funct3=010/011` | `i-type` | level0 | signed/unsigned min, max, -1, zero | Directed boundaries only. |
| `XORI`, `ORI`, `ANDI` | I-ALU opcode, `funct3=100/110/111` | `i-type` | level0 | zero, -1, alternating and high-bit masks | Directed masks only. |
| `SLLI` | I-ALU opcode, `funct3=001`, upper bits `0000000`, shamt `[0,31]` | `i-type`, `illegal-reserved` | level0/level1 | shifts 0, 1, 31; malformed upper bits trap | No exhaustive source-value sweep. |
| `SRLI` | I-ALU opcode, `funct3=101`, upper bits `0000000` | `i-type`, `illegal-reserved` | level0/level1 | shifts 0, 1, 31; malformed upper bits trap | Directed values only. |
| `SRAI` | I-ALU opcode, `funct3=101`, upper bits `0100000` | `i-type`, `illegal-reserved` | level0/level1 | negative high-bit values, shifts 0/1/31; malformed upper bits trap | Directed values only. |
| `ADD`, `SUB` | R opcode, `funct3=000`, `funct7=0000000/0100000` | `r-type`, `hazards`, `illegal-reserved` | level0/level1 | zero, carry/wrap, min/max, x0, producer distances; other `funct7` trap | No arithmetic overflow exception exists in RV32I. |
| `SLL` | R opcode, `funct3=001`, `funct7=0000000` | `r-type`, `illegal-reserved` | level0/level1 | shift counts 0, 31, and 32/63 masking; other `funct7` trap | Directed source values only. |
| `SLT`, `SLTU` | R opcode, `funct3=010/011`, `funct7=0000000` | `r-type` | level0 | signed/unsigned min, max, -1, zero | Directed boundaries only. |
| `XOR`, `OR`, `AND` | R opcode, `funct3=100/110/111`, `funct7=0000000` | `r-type` | level0 | zero, all-ones, alternating, high-bit values | Directed masks only. |
| `SRL`, `SRA` | R opcode, `funct3=101`, `funct7=0000000/0100000` | `r-type`, `illegal-reserved` | level0/level1 | shift counts 0/31/32/63, signed high bit; other `funct7` trap | Directed values only. |
| `LB`, `LBU` | load opcode, `funct3=000/100`; every byte address aligned | `load-store`, `hazards` | level0/level1 | all four word lanes, `0x80/0xff` sign vs zero extension, forwarded/load-use result | Region-boundary crossing is not exercised. |
| `LH`, `LHU` | load opcode, `funct3=001/101`; address bit 0 must be zero | `load-store`, `misaligned-policy` | level0/level2 | both legal halfword lanes, `0x8000/0xffff`, odd-address trap | Region-boundary crossing is not exercised. |
| `LW` | load opcode, `funct3=010`; address bits `[1:0]=00` | `load-store`, `hazards`, `misaligned-policy` | level0/level2 | zero/all-ones/high-bit words, load-use replay, offsets 1/2/3 trap samples | MMIO volatility remains component-owned. |
| `SB` | store opcode, `funct3=000`; every byte address aligned | `load-store`, `wrong-path` | level0/level1 | all four lanes, byte enable and adjacent-byte preservation, wrong-path suppression | Region-boundary crossing is not exercised. |
| `SH` | store opcode, `funct3=001`; address bit 0 must be zero | `load-store`, `misaligned-policy` | level0/level2 | both legal lanes, adjacent-half preservation, odd-address trap/no write | Region-boundary crossing is not exercised. |
| `SW` | store opcode, `funct3=010`; address bits `[1:0]=00` | `load-store`, `hazards`, `wrong-path`, `misaligned-policy` | level0/level1/level2 | aligned data/signature, forwarded store data, wrong-path suppression, offsets 1/2/3 trap samples | MMIO semantics remain separately specified. |
| `FENCE` | MISC-MEM opcode and `funct3=000`; this base implementation ignores `rd`, `rs1`, `fm`, predecessor, and successor fields and treats reserved configurations as `FENCE` | `fence-policy` | level2 | canonical full/empty masks plus nonzero ignored fields retire once with no instruction-specific effect | Single-hart cacheless implementation has no external ordering observer. |
| `FENCE.I` | MISC-MEM opcode and `funct3=001`; this Zifencei implementation ignores reserved `funct12`, `rs1`, and `rd` fields | `fence-policy` | level2 | canonical and all-nonzero ignored fields retire once with no instruction-specific effect | No runtime IMEM self-modification claim. |
| `CSRRW`, `CSRRS`, `CSRRC`, `CSRRWI`, `CSRRSI`, `CSRRCI` | SYSTEM opcode and `funct3=001/010/011/101/110/111`; address legality from `MAS_rv_csr.md` | `illegal-trap-runtime`, `illegal-reserved` | level1 | existing all-six execution, zero-source, `rd=x0`, read-only/unknown traps | Counter/LFSR cycle timing remains component-test owned. |
| `MRET` | exact encoding `0x30200073` | `illegal-trap-runtime`, `illegal-reserved`, `misaligned-policy` | level1/level2 | return from illegal and misalignment handlers | Nested traps and privilege stack are unsupported. |

## Negative Encoding And Policy Matrix

| Negative class | Required result | Executable test | Retire/CSR evidence |
| --- | --- | --- | --- |
| R-type `funct7` outside the legal function-specific values, including M-extension `0000001` | One illegal trap; no RF/memory effect | `illegal-reserved` | four raw words cover M-extension, bitwise, left-shift, and right-shift invalid `funct7`; cause 2 and no pre-trap effect. |
| Shift-immediate upper bits outside left-shift `0000000` and right-shift `0000000`/`0100000` | One illegal trap; no RF effect | `illegal-reserved` | separate malformed left- and right-shift raw words; cause 2. |
| JALR `funct3 != 000` | One illegal trap; no link write and no jump redirect | `illegal-reserved` | fault PC/raw word through retire and CSR reads. |
| Branch `funct3=010/011`, load `funct3=011/110/111`, store `funct3=011..111` | One illegal trap per word; no memory request/effect | `illegal-reserved` | cause 2; retire memory fields remain zero. |
| MISC-MEM reserved `funct3=010..111` | One illegal trap per reserved value | `fence-policy` | six cause-2 traps and exact raw words; FENCE/FENCE.I reserved operand fields are accepted and ignored. |
| `ECALL`, `EBREAK`, a write to read-only `mvendorid`, and an unknown CSR address | One illegal trap each, not an environment/breakpoint exception | `illegal-reserved` | cause 2 and exact raw word. |
| Unsupported opcode | One illegal trap | `illegal-reserved` | cause 2 and exact raw word. |
| Taken instruction target with bit 1 set | Instruction-address-misaligned trap; no link write/redirected instruction commit | `misaligned-policy` | cause 0, faulting control PC, bad target in `mtval`. |
| Misaligned half/word load | Load-address-misaligned trap; no destination write or memory effect | `misaligned-policy` | cause 4, fault PC, effective address. |
| Misaligned half/word store | Store-address-misaligned trap; no memory mutation/effect | `misaligned-policy` | cause 6, fault PC, effective address. |

## Focused Program Ownership

Each directory below contains one readable `.S` source and one
`frog.dv_rv32i_conformance_test.v1` descriptor. Shared architecture, ABI, linker,
memory-map, support-source, artifact, and generic-testbench defaults live once
in `src/dv/rv_cpu/tests/rv32i_conformance/suite.json`.

| Test ID | Primary intent | Regression |
| --- | --- | --- |
| `reset-start` | reset PC, raw `_start`, x0, deterministic signature | level0 |
| `r-type` | every legal R-type arithmetic/logic/shift operation | level0 |
| `i-type` | every legal I-type arithmetic/logic/shift operation | level0 |
| `upper-immediates` | LUI/AUIPC and U-immediate boundaries | level0 |
| `branch-jump` | every branch comparison, JAL/JALR links/targets | level0 |
| `load-store` | all load/store widths, lanes, sign extension, byte enables | level0 |
| `hazards` | Q103H/Q104H forwarding, RF bypass, load-use, store forwarding | level1 |
| `wrong-path` | no wrong-path retire, trap, register, or memory side effect | level1 |
| `illegal-reserved` | malformed/reserved/opcode/SYSTEM/CSR illegal behavior | level1 |
| `fence-policy` | FENCE/FENCE.I no-op retirement, ignored operand fields, and reserved `funct3` encodings | level2 |
| `misaligned-policy` | instruction/load/store alignment traps and no mutation | level2 |

Level 0 remains the fast architectural gate; Level 1 adds hazards and negative
coverage; Level 2 includes Levels 0/1 and adds policy cases. Hosted CI validates
all descriptors, cumulative expansion, and commands as `planned`; only a real
compiler plus ModelSim/Questa run is executed evidence. Real Level 2 runs are
manual, scheduled, or requested before merge while no simulator runner is
registered. A registered runner plus measured reliable runtime are prerequisites
before Level 2 can become a required live merge gate.

## Diagnostics And Evidence Boundary

A mismatch must name the conformance test ID/category, commit index, expected
and observed PC/instruction, DV-decoded instruction kind, expected and observed
register/memory/CSR/trap effects, generated image hash, simulator log, and the
configuration-owned next debug surface. Generated ELF/BIN/HEX/MIF, object,
disassembly, symbol, log, wave, and report files remain under `workdir/` and are
never source.

The matrix provides directed functional confidence, not exhaustive formal,
random, code-coverage, or privileged-architecture closure. Issues #48 and #49
must preserve these residual risks rather than promoting the evidence into a
broader claim.
