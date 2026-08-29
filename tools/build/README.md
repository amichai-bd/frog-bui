# build

Ownership: Python builder project and CLI implementation.

Entrypoint:

```text
python tools/build/frog_builder.py -bootstrap -tag local
```

The repo wrappers in `cfg/bin/` invoke this entrypoint as `frog-build`. The
issue #6 bootstrap slice implements hosted-safe targets only:

- `-bootstrap` - run the minimal builder target.
- `-host_check` - route to `tools/ci_check/host_check.py`.
- `-config_qa` - validate builder-owned config seeds.
- `-list_targets` - list implemented and planned target families.
- `-rtl_compile` - run the bootstrap RTL package/macro/datapath source check;
  with `-simulator`, also run local `vlib`/`vlog` and write
  `workdir/builder-logs/rtl_compile_*.log`.
- `-dv_compile` - validate the structured CPU testbench; add `-simulator` for ModelSim compilation
  (writes `workdir/builder-logs/dv_compile_*.log`).
- `-mmio_smoke` - compile and run the directed `rv_mmio` component test with
  ModelSim/Questa; use `-dry_run` for hosted-safe command-contract validation.
- `-ps2_smoke` - compile and run serialized PS2 receive, FIFO/MMIO, pop, error,
  and overflow coverage; use `-dry_run` for hosted-safe validation.
- `-uart_host_smoke` - compile and run UART host/control packet monitor/checker and
  UART host-bridge coverage; use `-dry_run` for hosted-safe validation.
- `-software_image -selector <name>` - build `c-smoke`, `mmio-basic`,
  `vga-pixel-smoke`, `console-demo`, or `fpga-demo`; add `-dry_run` to
  validate every manifest input and the artifact plan without a RISC-V toolchain.
- `-software_image_sim -selector <name>` - validate `c-smoke`; execute
  `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, or `console-demo`
  through SoC RTL. Use `-prebuilt` only for a hash-verified split-host image.
- `-regression -level level0|level1` - run checked-in CPU regression labels and collect logs.
- `-stats_collection` - normalize configured builder JSON into CI statistics.

For FPGA work, start with the
[beginner FPGA command guide](../../wiki/src/fpga/README.md). It answers which
command to run, whether the command creates software/MIF artifacts or a SOF,
whether it touches the board, and which flags apply. The direct automation
actions remain:

- `-quartus_synth -selector <name>` — analysis/synthesis; no final SOF or board programming.
- `-quartus_full_compile -selector <name>` — create a new SOF; does not program the board.
- `-mif_reload -selector <name>` — update MIF contents and create a new SOF; does not program the board.
- `-safe_program -selector <name>` — program an authenticated existing SOF over JTAG; does not compile.

Issue #29 also accepts friendly forms beginning with `-ip`, for example:

```text
frog-build -ip frog_cpu -test mmio-basic -dry_run
frog-build -ip frog_cpu -regress level1 -dry_run
frog-build -ip frog_cpu -software_image -selector fpga-demo -dry_run
frog-build -ip frog_cpu -fpga full -selector fpga-demo -dry_run
frog-build -ip frog_cpu -stats -dry_run
```

Without `-dry_run`, the resolved direct builder action executes. Dry-run only
prints the exact Python command. `-selector` is the clearer friendly spelling
for an FPGA software image; the older `-test` spelling remains supported.
Friendly `-software_image` builds only software/MIF artifacts. FPGA synth,
full, reload, and program resolve to the implemented builder actions above;
their real execution requires the applicable Quartus tools and, for program,
physical hardware on `runner:self-hosted`. Direct action `-dry_run` validates
the complete project/artifact/command plan without writing output or touching
hardware.

Later issues extend this directory with FPGA, statistics, and integration
behavior. See
`wiki/devops/python-builder.md`.

Use `python tools/build/frog_builder.py -regression -level <level> -dry_run` or
the equivalent `-dry-run` spelling to inspect the expanded manifest without
running tests. Use `-label <test-label>` for one stable test label and `-json`
for machine-readable results. Generated logs use the manifest's
`reporting.output_root`, currently ignored `workdir/regression/`. Per-test
timeouts and required markers are enforced; overall runtime budgets and runner
names are policy metadata. Execution is always fail-fast for Issue #18.

`-stats_collection` reads `cfg/ci/stats_collection.json` and writes
`ci-stats.json` plus `ci-stats.md` below `workdir/reports/ci-stats/`. Use
`-dry_run`/`--dry-run` to validate the contract without inputs or output, and
`-json` for machine-readable terminal output.
