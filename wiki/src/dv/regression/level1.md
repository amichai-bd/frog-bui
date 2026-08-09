# Platform Level1 Regression

Level1 is the broader platform review-confidence suite. It includes all level0 tests
and adds the implemented structured-testbench compile, software-image
contracts, and executable SoC software integration. Its 1320-second suite budget is a planning expectation;
only the individual manifest timeouts are enforced.

Run it with:

```text
python tools/build/frog_builder.py -regression -level level1
```

The expanded labels are:

| Label | Purpose |
| --- | --- |
| `uart-debug-smoke` | Inherited UART packet and debug-bridge simulation. |
| `mmio-register-smoke` | Inherited directed MMIO component simulation. |
| `ps2-keyboard-smoke` | Inherited serialized PS2 receiver, FIFO, MMIO, and error simulation. |
| `vga-display-smoke` | Inherited VGA storage, glyph, raster, and status simulation. |
| `cpu-rv32i-smoke` | Inherited real architectural level0 simulation. |
| `cpu-dv-compile` | Compile the structured CPU testbench with ModelSim. |
| `cpu-software-image-contract` | Validate the current `c-smoke` software-image/DV integration contract. |
| `mmio-basic-soc-software` | Build and execute `mmio-basic` through CPU/memory/MMIO RTL with retire-reference and side-effect checks. |
| `vga-pixel-software-contract` | Validate the VGA text/custom-glyph demo image/descriptor contract. |
| `console-demo-software-contract` | Validate the callback-fed console/VGA demo image/descriptor contract without connected PS/2 semantics. |

Run level1 nightly, before milestone integration, or before merge when a
platform change crosses RTL, DV, and software-image boundaries. It is scheduled,
pre-merge-on-request, or manual on a registered self-hosted simulator runner;
it is not a GitHub-hosted PR requirement.

The runner values are CI-scheduling metadata. The builder reports them but does
not verify runner identity; simulator-backed actions require ModelSim or Questa
on `PATH` in the selected self-hosted or local environment.

The `c-smoke`, VGA-pixel, and console software-image entries remain contract
checks and do not claim RTL CPU simulation. `mmio-basic-soc-software` is the
executable exception and requires its SoC summary plus PASS markers.
`fpga-demo` remains outside the regression because its live
loop is board-visible and physical execution depends on later FPGA issues.
