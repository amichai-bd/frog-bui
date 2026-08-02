# CPU Testbench Scoreboard

`rv_cpu_scoreboard` asks `rv_cpu_reference_model_hook` to predict one expected
record for every ordered committed event, then compares all currently available
`t_retire` fields: PC, instruction, register-write enable/destination/data,
memory valid/direction/address/write-data/read-data/byte-enable, trap, and trap
cause. A mismatch reports category, retire index, field name, expected value,
and actual value. Unsupported model instructions, timeouts, missing retires,
and missing load-use observations are also failures.

The smoke runs a non-failing intentional mismatch probe before DUT execution.
Its `EXPECTED-MISMATCH` line demonstrates the same retire index, field, and
expected-versus-actual diagnostic shape used by real failures.

Focused decoder-legality checks reject an M-extension instruction, a reserved
R-type `funct7`, a reserved shift-immediate upper encoding, and a nonzero JALR
`funct3`. Each check also verifies that model PC, all registers, every DMEM
byte, and the observed-commit count remain unchanged. The same focused checks
compare legal ADD, SUB, SRL, SRA, SLLI, SRLI, and SRAI encodings directly
against their expected DV-owned full-instruction enum values.
