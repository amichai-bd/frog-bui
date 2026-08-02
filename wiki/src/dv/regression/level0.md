# CPU Level0 Regression

Level0 is the fast architectural gate for normal CPU RTL, DV, and software
iteration. It should stay small enough for per-PR execution on a self-hosted or
local simulator environment. Its 180-second suite budget is a planning
expectation; the builder enforces the `cpu-rv32i-smoke` test's 180-second
per-test timeout.

Run it with:

```text
python tools/build/frog_builder.py -regression -level level0
```

The manifest currently selects the `cpu-rv32i-smoke` label. That test runs the
real `rv32i-smoke` ModelSim flow, including the committed-instruction reference
model, scoreboard, decoder-legality checks, and final testbench summary.

Run level0 before review for changes to CPU RTL, CPU DV, the RV32I smoke image,
or the reference-model/retirement contract. Hosted CI validates the manifest;
the real suite remains `required-code` on a registered self-hosted simulator
runner because GitHub-hosted runners do not provide ModelSim.

The manifest runner value is scheduling metadata. The builder reports it but
does not verify runner identity; the selected smoke fails normally if ModelSim
or Questa is unavailable on `PATH`.

Required evidence is exit status zero plus `TB summary:` and `RESULT: PASS` in
the per-test log.
