# FROG DE10-Lite Board Project

This directory contains the checked-in source inputs for the FROG RV32I
DE10-Lite project:

- `frog_cpu_de10_lite_top.sv` binds the CPU/platform, UART host/control, PS/2, VGA,
  switches, keys, LEDs, and seven-segment displays;
- `frog_de10_25mhz_pll.sv`, `frog_clock_divider.sv`, and
  `rv_button_reset_sync.sv` own the portable clock/reset contract;
- `frog_quartus_imem.sv`, `frog_quartus_dmem.sv`, and
  `frog_quartus_vga_ram.sv` realize the large memories as MAX 10 block RAM only
  for the Quartus board build;
- `frog_cpu_de10_lite.qpf`, `.qsf`, and `.sdc` own the Quartus project, pins,
  source list, macros, and timing constraints; and
- `build.yaml` is the builder-facing board manifest.

Issue #31 checks in these reproducible inputs. Issue #32 materializes them with
the selected software-image MIFs and runs builder-owned Quartus synthesis/full
compile. Generated projects and normalized reports use
`workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/`; direct dry-run validates the
contract without creating that path. The stable `frog_de10_25mhz_pll` interface
continues to use the portable implementation unless a later materializer adds a
compatible vendor implementation.

`db/`, `incremental_db/`, `output_files/`, MIFs, SOFs, POFs, reports, and
materialized projects are generated output and must not be committed.
