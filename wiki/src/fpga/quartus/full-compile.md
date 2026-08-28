# Quartus Full-Compile Contract

The Python builder owns the complete DE10-Lite Quartus flow. The direct
automation commands are:

```text
python tools/build/frog_builder.py -quartus_full_compile -selector c-smoke
python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo
python tools/build/frog_builder.py -quartus_full_compile -selector fpga-demo -software_toolchain wsl
```

The equivalent friendly forms are:

```text
frog-build -ip frog_cpu -fpga full -test c-smoke
frog-build -ip frog_cpu -fpga full -test fpga-demo
```

## Execution Contract

Full compile uses the same checked-in-input validation, selected software-image
build, hash checks, and generated project materialization as synthesis. The
materialized sources bind selected IMEM/DMEM MIFs and the eight derived VGA
byte-lane MIFs through corresponding `altsyncram.init_file` parameters. The MAX
10 ERAM configuration preserves those contents in the base SOF. The action
requires all ten bindings in the synthesis RAM Summary before accepting the
selected-image initialization. It then runs native Quartus:

On Windows, the optional `-software_toolchain wsl` changes only the preceding
software-image build. The manifest/hash handoff must complete successfully
before the builder invokes:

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

The Quartus return code, outputs, and timing evidence are authoritative. A zero
return code with any missing required output is a failure. The builder inspects
the command output, `.sta.rpt`, and `.flow.rpt`. Acceptance requires an
authoritative successful flow-status table, a successful Timing Analyzer
summary, and numeric nonnegative worst-case setup, hold, recovery, removal, and
minimum-pulse-width slack. Explicit timing-failure signatures also reject the
run. Any detected timing failure makes the action fail even when every file,
including the SOF, exists. Constraint-coverage warnings are retained separately
in `timing.warnings`; the current board SDC constrains its two clocks but does not
yet declare external I/O delays. Reviewers still inspect that warning and timing
detail; the machine check is the minimum clock-closure gate, not a replacement
for board-level I/O review.

The checked-in QSF fixes the fitter seed at `2`. For the current unified-UART
design this seed closes the 50 MHz CPU setup requirement; the default seed
missed by 0.110 ns while seed 2 produced positive slack in the diagnostic fit.
The normal full-compile timing gate remains authoritative for every source change.

A new real invocation first invalidates the prior generated root for the same
selector and flow. An early tool, software-image, or materialization failure
therefore cannot leave an older PASS report or SOF at the stable paths.

## Dry Run, Failure, And Runner Policy

`-dry_run` is write-free and does not require Quartus or the RISC-V compiler. It
reports the exact planned command, project directory, selected image, selected
software-toolchain backend, required reports, and SOF path. A real action fails
actionably when native `quartus_sh` or the selected native/WSL software
toolchain is missing and directs the user to a licensed `runner:self-hosted`
host.

Full compile is manual and hardware-licensed-only. Hosted CI validates the
Python tests, board/config contracts, and dry-run path; it does not execute the
licensed flow. The successful project/database and normalized
evidence are the only base accepted by the [MIF-reload flow](mif-reload.md).
They are also an accepted authenticated base for the
[safe programming flow](../de10_lite/programming.md).

On Windows, the two-hour timeout contains native Quartus in a kill-on-close
Job Object assigned before it can spawn children. The optional WSL software
stage uses discovered `setsid`, GNU `timeout`, and external `kill` tools
plus verified process-group cleanup after every direct-tool exit. A surviving
descendant or unverifiable
cleanup is a failure and cannot later populate the stable output root.
