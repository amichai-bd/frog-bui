# Quartus Full-Compile Contract

The Python builder owns the complete DE10-Lite Quartus flow. The direct
automation commands are:

```text
python tools/build/frog_builder.py -quartus_full_compile -selector c-smoke
python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo
```

The equivalent friendly forms are:

```text
frog-build -ip frog_cpu -fpga full -test c-smoke
frog-build -ip frog_cpu -fpga full -test fpga-demo
```

## Execution Contract

Full compile uses the same checked-in-input validation, selected software-image
build, hash checks, and generated project materialization as synthesis. It then
runs:

```text
quartus_sh --flow compile frog_cpu_de10_lite
```

from the materialized board project directory. This invokes analysis and
synthesis, fitting, timing analysis, and assembler/programming-file generation.
The builder does not program a board.

A successful action requires all of these generated outputs below the
materialized `output_files/` directory:

| Output | Evidence |
| --- | --- |
| `frog_cpu_de10_lite.map.rpt` | Analysis/synthesis and resource-inference report. |
| `frog_cpu_de10_lite.fit.rpt` | Fitter, placement, pin, and fitted-resource report. |
| `frog_cpu_de10_lite.sta.rpt` | TimeQuest timing report for the declared clocks/constraints. |
| `frog_cpu_de10_lite.flow.rpt` | Overall Quartus flow report. |
| `frog_cpu_de10_lite.sof` | Assembler-produced SRAM Object File for the declared project/revision. |

The Quartus return code and outputs are both authoritative: a zero return code
with any missing required output is a failure. Timing closure and warnings must
be reviewed in the generated reports; file presence alone does not convert a
reported timing failure into a pass.

## Dry Run, Failure, And Runner Policy

`-dry_run` is write-free and does not require Quartus or the RISC-V compiler. It
reports the exact planned command, project directory, selected image, required
reports, and SOF path. A real action fails actionably when `quartus_sh` is
missing and directs the user to a licensed `runner:self-hosted` host.

Full compile is manual and hardware-licensed-only. Hosted CI validates the
Python tests, board/config contracts, and dry-run path; it does not execute the
licensed flow. Programming remains Issue #34 scope, and MIF reload/compatibility
remains Issue #33 scope.
