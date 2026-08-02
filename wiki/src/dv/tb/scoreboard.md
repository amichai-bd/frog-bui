# CPU Testbench Scoreboard

`rv_cpu_scoreboard` compares ordered committed events with the directed RV32I
smoke expectations. A mismatch reports category, retire index, field name,
expected value, and actual value. It also reports timeout, missing retire,
unexpected drain, and missing load-use observations.

This directed table preserves issue #15 coverage. It is not the architectural
reference model; issue #17 replaces prediction with model-produced expectations.
