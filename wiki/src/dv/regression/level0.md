# Level 0 Fast Regression

Level 0 is the fast architectural/component gate for normal CPU/platform
iteration. Its 1680-second planning budget equals the sum of all eight configured
per-test timeouts; no test or coverage was removed to meet the budget. The
builder enforces each individual timeout.

```text
python tools/build/frog_builder.py -regression -level level0
```

The manifest selects `uart-host-smoke`, `mmio-register-smoke`,
`csr-trap-smoke`, `regfile-structure-smoke`, `ps2-keyboard-smoke`,
`vga-display-smoke`, `cpu-rv32i-smoke`, and `cpu-rv32i-conformance-level0`.
The conformance entry expands into six focused reset/start, R-type, I-type,
upper-immediate, branch/jump, and naturally aligned load/store programs. The
CSR test checks legal operations, read-only/unknown
access traps, direct redirects, `mret`, reset, masks, inhibit, 64-bit counter
rollover, trap exclusion from `minstret`, stall/debug-hold counter policy, and
LFSR behavior. The CPU smoke uses the independent committed-instruction model
and includes a flushed illegal word.

Run Level 0 before review for changes to CPU/peripheral RTL or DV, CSR/trap
behavior, the RV32I image, or the reference-model/retirement contract. Real
execution requires ModelSim/Questa on a local or registered self-hosted runner.
Hosted `-dry_run` reports planned tests only. Required evidence is exit zero
plus every configured summary and `RESULT: PASS` marker.

## Issue #133 Register-File Gate

`regfile-structure-smoke` is a level0 120-second self-hosted component gate.
It requires `Regfile TB summary:` and `RESULT: PASS`, and covers x0, all legal
addresses, dual asynchronous reads, Q104H collision bypass, back-to-back
writes, reset, suppression, and X/Z address behavior. The level remains a
planned contract in hosted dry-runs.

The joystick extension also repairs two stale harness contracts encountered
while running this gate: UART uses its current `UART host TB summary:` marker,
and the standalone PS/2 MMIO test ties the unused host request to idle so
unknown host controls cannot corrupt FIFO side effects. No peripheral RTL
behavior changes are needed for these repairs.
