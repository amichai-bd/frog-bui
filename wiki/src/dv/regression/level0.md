# CPU Level0 Regression

Level0 is the fast architectural gate for normal CPU RTL, DV, and software
iteration. It should stay small enough for per-PR execution on a registered
self-hosted simulator runner, with a current suite budget of 180 seconds.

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

Required evidence is exit status zero plus `TB summary:` and `RESULT: PASS` in
the per-test log.

