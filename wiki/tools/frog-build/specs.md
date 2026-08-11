# Tool Specification: frog-build

## Contract

`cfg/bin/frog-build` and `cfg/bin/frog-build.cmd` remain thin wrappers around
`tools/build/frog_builder.py`. The Python entrypoint accepts either a direct
builder action or a friendly form beginning with `-ip`.

Normal friendly mode executes the resolved builder action in the same process.
`-dry_run`/`--dry-run` only prints the command and does not execute the selected
action, create output, probe a simulator, call a vendor tool, or touch hardware.
`-json` makes dry-run resolution machine-readable and is forwarded to a normally
executed action.

Supported IP spellings are `frog_cpu` and the configuration-owned `rv_cpu`.

## Friendly Mapping

### Simulation And Test Selectors

| Friendly Form | Resolved Builder Arguments |
| --- | --- |
| `frog-build -ip frog_cpu -test uart-debug-smoke` | `-uart_debug_smoke` |
| `frog-build -ip frog_cpu -test mmio-register-smoke` | `-mmio_smoke` |
| `frog-build -ip frog_cpu -test ps2-keyboard-smoke` | `-ps2_smoke` |
| `frog-build -ip frog_cpu -test vga-display-smoke` | `-vga_smoke` |
| `frog-build -ip frog_cpu -test cpu-rv32i-smoke` | `-rv32i_smoke` |
| `frog-build -ip frog_cpu -test cpu-dv-compile` | `-dv_compile -simulator` |
| `frog-build -ip frog_cpu -test c-smoke` | `-software_image_sim -selector c-smoke` |
| `frog-build -ip frog_cpu -test mmio-basic` | `-software_image_sim -selector mmio-basic` |
| `frog-build -ip frog_cpu -test vga-pixel-smoke` | `-software_image_sim -selector vga-pixel-smoke` |
| `frog-build -ip frog_cpu -test console-demo` | `-software_image_sim -selector console-demo` |

### Regression, Lint, FPGA, And Statistics

| Friendly Form | Resolved Builder Arguments |
| --- | --- |
| `frog-build -ip frog_cpu -regress level0` | `-regression -level level0` |
| `frog-build -ip frog_cpu -regress level1 -label <label>` | `-regression -level level1 -label <label>` |
| `frog-build -ip frog_cpu -lint` or `-lint rtl` | `-rtl_compile` |
| `frog-build -ip frog_cpu -lint dv` | `-dv_compile` |
| `frog-build -ip frog_cpu -fpga synth -test c-smoke` | `-quartus_synth -selector c-smoke` |
| `frog-build -ip frog_cpu -fpga full -test fpga-demo` | `-quartus_full_compile -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga reload -test fpga-demo` | `-mif_reload -selector fpga-demo` |
| `frog-build -ip frog_cpu -fpga program -test fpga-demo` | `-safe_program -selector fpga-demo` |
| `frog-build -ip frog_cpu -stats` | `-stats_collection` |

FPGA resolution is frontend evidence only. Until the later builder-owned FPGA
issues implement those direct actions, normal execution returns the builder's
clear `action ... is not implemented` usage error. Dry-run prints the future
builder command without claiming Quartus, programming, or board execution.

## Output And Errors

- Text dry-run prints one command beginning with
  `python tools/build/frog_builder.py`.
- JSON dry-run reports `target`, `ok`, `dry_run`, `resolved_argv`, and `command`.
- Exactly one primary mode is required: test, regression, lint, FPGA, or stats.
- `-fpga` requires `-test <image-selector>`; `-label` requires `-regress`.
- Unknown IPs, tests, levels, FPGA flows, flags, and conflicting modes return
  exit code `2` with an actionable error.
- A resolved action returns its existing builder exit code and output unchanged.

## Validation

```text
python -m unittest tools.build.test_frog_builder.FriendlyBuilderCliTests -v
python tools/build/frog_builder.py --help
python tools/build/frog_builder.py -ip frog_cpu -test mmio-basic -dry_run
python tools/build/frog_builder.py -ip frog_cpu -fpga program -test fpga-demo -dry_run -json
```

Generated simulator, FPGA, and statistics outputs retain their owning builder
policies under ignored `workdir/`; command resolution itself creates none.
