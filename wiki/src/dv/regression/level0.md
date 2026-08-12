# CPU, UART, MMIO, CSR, PS2, And VGA Level0 Regression

Level0 is the fast architectural/component gate for normal CPU/platform
iteration. Its 840-second planning budget equals the sum of all six configured
per-test timeouts; no test or coverage was removed to meet the budget. The
builder enforces each individual timeout.

```text
python tools/build/frog_builder.py -regression -level level0
```

The manifest selects `uart-debug-smoke`, `mmio-register-smoke`,
`csr-trap-smoke`, `ps2-keyboard-smoke`, `vga-display-smoke`, and
`cpu-rv32i-smoke`. The CSR test checks legal operations, read-only/unknown
access traps, direct redirects, `mret`, reset, masks, inhibit, 64-bit counter
rollover, trap exclusion from `minstret`, stall/debug-hold counter policy, and
LFSR behavior. The CPU smoke uses the independent committed-instruction model
and includes a flushed illegal word.

Run level0 before review for changes to CPU/peripheral RTL or DV, CSR/trap
behavior, the RV32I image, or the reference-model/retirement contract. Real
execution requires ModelSim/Questa on a local or registered self-hosted runner.
Hosted `-dry_run` reports planned tests only. Required evidence is exit zero
plus every configured summary and `RESULT: PASS` marker.
