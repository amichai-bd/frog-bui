# FROG DE10-Lite Board Project

This directory contains the checked-in source inputs for the FROG RV32I
DE10-Lite project:

- `frog_cpu_de10_lite_top.sv` binds the CPU/platform, UART/debug, PS/2, VGA,
  switches, keys, LEDs, and seven-segment displays;
- `frog_de10_25mhz_pll.sv`, `frog_clock_divider.sv`, and
  `rv_button_reset_sync.sv` own the portable clock/reset contract;
- `frog_cpu_de10_lite.qpf`, `.qsf`, and `.sdc` own the Quartus project, pins,
  source list, and timing constraints; and
- `build.yaml` is the builder-facing board manifest.

Issue #31 checks in these reproducible inputs. Issue #32 owns builder-driven
Quartus synthesis/full compile and may materialize vendor PLL implementation
details behind the stable `frog_de10_25mhz_pll` interface.

`db/`, `incremental_db/`, `output_files/`, MIFs, SOFs, POFs, reports, and
materialized projects are generated output and must not be committed.
