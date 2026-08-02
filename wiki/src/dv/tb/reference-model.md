# CPU RV32I Reference Model

`rv_cpu_reference_model_hook` is the architectural predictor used by the CPU
scoreboard. It loads the same checked-in program image as the BFM, but owns an
independent PC, 32-entry register file, and byte-addressed DMEM image. For every
ordered event from `rv_cpu_retirement_tracker`, it fetches and decodes the
instruction at the model PC, predicts architectural side effects, advances its
own state, and returns a `t_rv_cpu_expect` record. It never reads private DUT
pipeline, forwarding, stall, or register-file state.

The model covers the implemented milestone subset: LUI, AUIPC, RV32I register
and immediate ALU operations, signed and unsigned branches, JAL/JALR, LB/LBU,
LH/LHU, LW, and SB/SH/SW. CSR, SYSTEM, FENCE, traps, exceptions, and misaligned
access behavior remain outside the implemented RTL subset. `predicts_architecture()`
therefore returns true for the active model, while an unsupported committed
instruction is an actionable scoreboard failure.

The model independently decodes each raw instruction into the DV-owned
`t_rv32i_instruction` enum before executing architectural behavior. Decode
reuses architectural opcode and `funct3` names from `rv_pkg` while validating
complete R-type `funct7`, shift-immediate upper bits, and JALR `funct3` itself.
M-extension and reserved encodings decode to `RV32I_INSTR_ILLEGAL`. Prediction
calculates only temporary expected state; an illegal instruction returns before
PC, register, DMEM, or observed-commit state is updated.

Expected records contain PC, instruction, x0-qualified register writeback,
memory address/direction/data/width, and the currently zero trap fields. The
model uses the program image rather than the DUT's reported instruction, so an
instruction-stream mismatch cannot silently steer prediction back into line.
