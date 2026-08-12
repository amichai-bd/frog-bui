# CPU RV32I Reference Model

`rv_cpu_reference_model_hook` is the independent architectural predictor used
by the CPU scoreboard. It loads the program image but owns a separate PC,
32-register file, byte-addressed memory, MMIO mirrors, and supported CSR/trap
state. For every ordered commit it fetches and decodes the raw instruction at
the model PC; it never consumes DUT decoder outputs, forwarding choices,
private registers, or private CSR state.

## Implemented Prediction

The model covers RV32I LUI/AUIPC, register/immediate ALU, signed/unsigned
branches, JAL/JALR, byte/half/word loads and stores, all six CSR instruction
encodings, illegal instruction/CSR traps, and `mret`. CSR decode derives the
address, operation, register/immediate source, `rd=x0`, and zero-source write
suppression directly from instruction bits.

The architectural CSR model owns identity values plus `mtvec`,
`mcountinhibit`, `mscratch`, `mepc`, `mcause`, and `mtval`. Counter/LFSR value
rules are independently checked by the cycle-directed `tb_csr_smoke`; they are
not inferred from a committed instruction count because `mcycle` deliberately
continues through stall and debug hold. The executable architectural program
does not use counter/LFSR values as control inputs.

Unsupported CSR address, write to a read-only CSR, illegal opcode, reserved
encoding, and unsupported SYSTEM instruction predict one illegal trap:
`mepc=model_pc`, `mcause=2`, `mtval=raw_instruction`, then `model_pc=mtvec`.
`mret` predicts `model_pc=mepc`. A legal CSR operation returns the pre-write
value, applies write/set/clear semantics, and updates model state only when the
encoding actually writes.

## Independence And Negative Behavior

The program image, not the DUT-reported instruction, steers prediction, so an
instruction mismatch cannot pull the model back into alignment. The DV-owned
`t_rv32i_instruction` enum validates complete funct fields. Focused checks
directly decode all six CSR encodings plus legal base encodings and reject
M-extension/reserved forms.

Only `retire_valid_Q104H` observations become model events. The monitor also
counts any retire asserted during reset or acknowledged debug hold as an
independent failure. The RV32I image places an illegal word on a taken-branch
wrong path, proving a flushed/killed illegal instruction generates neither a
trap nor a model step. The executable trap image checks exactly three trap
events, so a replayed, held, or duplicated fault fails.

Expected records contain PC, instruction, x0-qualified register writeback,
memory/MMIO effects, CSR valid/write/address/pre-value/new-value, trap flag, and
trap cause. Unsupported committed behavior is an actionable model failure.
