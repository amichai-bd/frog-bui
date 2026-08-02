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
