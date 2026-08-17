# CPU RV32I Reference Model

`rv_cpu_reference_model_hook` is the independent architectural predictor used
by the CPU scoreboard. It loads the program image but owns a separate PC,
32-register file, byte-addressed memory, MMIO mirrors, and supported CSR/trap
state. For every ordered commit it fetches and decodes the raw instruction at
the model PC; it never consumes DUT decoder outputs, forwarding choices,
private registers, or private CSR state.

## Implemented Prediction

The model covers RV32I LUI/AUIPC, register/immediate ALU, signed/unsigned
branches, JAL/JALR, byte/half/word loads and stores, forward-compatible
FENCE/FENCE.I legality, all six CSR instruction encodings, illegal instruction/CSR traps,
instruction/load/store address-misalignment traps, and `mret`. CSR decode
derives the address, operation, register/immediate source, `rd=x0`, and
zero-source write suppression directly from instruction bits.

The architectural CSR model owns identity values plus `mtvec`,
`mcountinhibit`, `mscratch`, `mepc`, `mcause`, and `mtval`. Counter/LFSR value
rules are independently checked by the cycle-directed `tb_csr_smoke`; they are
not inferred from a committed instruction count because `mcycle` deliberately
continues through stall and debug hold. The executable architectural program
does not use counter/LFSR values as control inputs.

Unsupported CSR address, write to a read-only CSR, illegal opcode, reserved
encoding, and unsupported SYSTEM instruction predict one illegal trap:
`mepc=model_pc`, `mcause=2`, `mtval=raw_instruction`, then `model_pc=mtvec`.
Taken branch/JAL/JALR targets that are not four-byte aligned predict cause 0;
misaligned halfword/word loads predict cause 4, and misaligned halfword/word
stores predict cause 6. These exceptions preserve `mepc=model_pc`, set
`mtval` to the faulting target/address, redirect to `mtvec`, and suppress the
faulting register, memory, CSR, and control-flow effect. Legal FENCE and
FENCE.I retire once as architectural no-ops under the cacheless single-hart
policy in `wiki/src/dv/tests/rv32i-conformance-matrix.md`.
`mret` predicts `model_pc=mepc`. A legal CSR operation returns the pre-write
value, applies write/set/clear semantics, and updates model state only when the
encoding actually writes.
## Platform Images And Volatile Input

Executable SoC environments initialize the model from the same verified IMEM,
DMEM, VGA-text, and VGA-font binary set given to the DUT adapter. The model owns
separate byte-addressed DMEM, VGA text, and VGA font arrays at the canonical
memory-map regions; stores and loads update/read those arrays independently of
DUT storage hierarchy. MMIO mirrors remain model-owned for deterministic board
registers.

PS2 DATA, STATUS, and CONTROL reads are the explicit volatile-input exception.
For an aligned retired word load at those offsets, the model adopts the public
retired `mem_rdata` value instead of predicting asynchronous FIFO state from DUT
internals. That adopted value may drive subsequent architectural prediction,
but it is not PS2 correctness evidence: serialized pin stimulus, FIFO/error
state, malformed-entry recovery, translated output, and final control state are

## Independence And Negative Behavior

The program image, not the DUT-reported instruction, steers prediction, so an
instruction mismatch cannot pull the model back into alignment. The DV-owned
`t_rv32i_instruction` enum validates complete funct fields. Focused checks
directly decode all six CSR encodings, both legal MISC-MEM `funct3` classes
with ignored operand fields, and legal base encodings while rejecting
M-extension, reserved R/shift/JALR forms, and reserved MISC-MEM `funct3`.

Only `retire_valid_Q104H` observations become model events. The monitor also
counts any retire asserted during reset or acknowledged debug hold as an
independent failure. The RV32I image places an illegal word on a taken-branch
wrong path, proving a flushed/killed illegal instruction generates neither a
trap nor a model step. The focused conformance programs check exactly twenty-two
illegal/reserved traps, six reserved-MISC-MEM traps, and eleven alignment
traps. Each program declares its exact count, so a replayed, held, duplicated,
or missing fault fails.

Expected records contain PC, instruction, x0-qualified register writeback,
memory/MMIO effects, CSR valid/write/address/pre-value/new-value, trap flag, and
trap cause. Diagnostics also name the independently decoded instruction kind;
unsupported committed behavior is an actionable model failure.
