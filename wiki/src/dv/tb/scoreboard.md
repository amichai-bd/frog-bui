# CPU Testbench Scoreboard

`rv_cpu_scoreboard` consumes the ordered committed-event mailbox and asks the
independent raw-instruction model for one expected record per event. It compares
every public `t_retire` field: PC, instruction, register write, memory effect,
CSR effect, trap flag, and trap cause.

## Diagnostics

Every field failure names category, commit index, field, expected value, and
observed value. After any event mismatch, one `FAIL-CONTEXT` line always prints
the complete required context together: commit index, expected/observed PC,
expected/observed instruction, expected/observed CSR address,
expected/observed trap flag, and expected/observed trap cause. This keeps an
illegal-CSR failure actionable without a waveform.

The non-failing intentional mismatch probe emits `EXPECTED-MISMATCH` before
DUT execution to demonstrate the base diagnostic format. Unsupported model
instructions, timeout, missing commits, missing load-use stall, retire during
reset, and retire during debug hold are failures.

## Focused Checks

Decoder-legality checks compare ADD/SUB/shift and all six CSR encodings directly
against the DV-owned full-instruction enum, and reject M-extension, reserved
R-type/shift, and invalid JALR encodings. The RV32I program contains a flushed
illegal word. The trap-runtime scoreboard counts exactly three committed trap
events while comparing `mepc`/`mcause`/`mtval` behavior through subsequent CSR
reads and `mret` control flow.
