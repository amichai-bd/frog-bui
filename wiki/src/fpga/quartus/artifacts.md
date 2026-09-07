# Quartus Materialization And Artifact Contract

All Quartus projects, databases, reports, logs, staged MIFs, and SOFs are
generated output. Checked-in source remains under `src/`, `cfg/`, `tools/`, and
`wiki/`; nothing under `workdir/` is source of truth.

## Generated Layout

For selector `<image>` and action `<flow>`, the stable root is:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/<flow>/
```

The current flows are `quartus_synth`, `quartus_full_compile`, `mif_reload`, and `safe_program`.

| Generated path | Contract |
| --- | --- |
| `materialization.json` | Synthesis/full compile use `frog.quartus_materialization.v1`; reload uses `frog.mif_reload_materialization.v1` and also names the compatible base plus replacement MIF hashes. |
| `project/src/fpga/rv_cpu/de10_lite/` | Quartus working directory containing copied QPF/QSF/SDC/board sources. |
| `project/src/rtl/` | Mirrored QSF RTL sources and recursive include dependencies. |
| `project/src/fpga/rv_cpu/de10_lite/mif/` | Four selected source MIFs plus four byte-lane files derived from each word-wide VGA text/font MIF. |
| `project/src/fpga/rv_cpu/de10_lite/output_files/` | Quartus reports and, for full compile, `frog_cpu_de10_lite.sof`. |
| `reports/<flow>.json` | Normalized `frog.quartus_flow.v1` machine report. |
| `reports/<flow>.md` | Reviewer-facing result, command, and artifact table. |
| `reports/<flow>.log` | Complete captured Quartus stdout/stderr. |
| `safe_program/authenticated/<project>.sof` | Ephemeral exact-byte snapshot passed to `quartus_pgm`; its hash must equal the authenticated source SOF. |

The `safe_program` root contains normalized reports/logs plus one private
authenticated programming snapshot. The snapshot is copied only after source
provenance passes, must retain the exact source SHA-256, is protected from
overlapping safe-program attempts by a selector lock, and is never a second
source of truth.

Every real attempt deletes and recreates the selected selector/flow root before
tool resolution. Before recursive deletion, the builder rejects any symlink or
Windows reparse point at or above that flow root and verifies that the resolved
target remains under the repository's declared generated root. Synthesis and
full compile use separate roots, so one action cannot silently satisfy another
action from stale outputs. An early failure may leave that root absent, but
cannot leave previous PASS evidence current. Dry-run does not invalidate or
create generated output.

## Software-Image Boundary

`src/fpga/rv_cpu/de10_lite/build.yaml` declares `fpga-demo` as the deterministic
default. A direct Quartus action without `-selector` uses that image;
`-selector <image>` overrides it. The friendly `frog-build -fpga ...` form requires `-selector <image>` and maps
that selection unchanged to the direct action; the historical `-test <image>`
spelling remains an exact alias.

The action accepts only a successful `frog.generated_software_image.v1`
manifest whose selector matches the request. Every staged source MIF path and
SHA-256 must match that manifest. The builder then derives four deterministic
little-endian byte-lane MIFs from each 32-bit VGA text/font MIF. The generated
QSF names the two word-wide and eight byte-lane files actually bound to RAM; the
checked-in QSF remains unchanged. Checked-in board-manifest entries pair those
filenames with concrete wrapper hierarchy fragments, and each wrapper forwards
its filename to `altsyncram.init_file` with initialized power-up enabled. The
materialization manifest hashes every bound file. A base SOF is not accepted as
selected-image evidence unless the synthesis RAM Summary names all ten files
under their configured hierarchies without a MIF-width truncation warning. A
filename reported under a dummy, wrong, or crossed RAM instance is a hard
failure.

The software-image manifest also records whether GCC/binutils ran natively or
through explicitly selected WSL. The final handoff independently compares that
manifest provenance and the software report against the backend selected by the
top-level Quartus action; agreement between two stale or substituted records is
not enough. The builder also requires `status: success`, repository-contained
paths, and matching hashes before copying any MIF. Quartus itself remains a
native host process. Failure in either side of this split-host boundary fails
the action and cannot be converted to success by existing files.

Reload accepts only the explicitly selected base selector's successful current full-compile report,
materialization, structural-source hashes, memory-binding evidence, vendor
artifact SHA-256 values, complete project/database fingerprints, and SOF. It
rechecks timing/RAM evidence, authenticates the isolated copy, then replaces all
ten bound files from the hash-verified generated-image manifest and runs
database update plus
assembler. Base-SOF initialization alone is not compatibility evidence; see
[the MIF-reload contract](mif-reload.md).

## Normalized Report Fields

A validated plan or executed-flow JSON report names at least: schema,
target/flow, selector, project, runner, dry-run/status/ok, reason, resolved tool
and command, timeout, generated project and materialization paths,
software-image summary, required artifact paths/presence/SHA-256, missing artifacts,
return code, output tail, prior-output invalidation state, timing evidence, and
written paths. Full-compile reports add deterministic complete-project and
fitted-database fingerprints. Reload reports add base compatibility, both native
commands, design/project/database/SOF hashes, artifact sizes, exact ten-binding
processing records, assembler-report evidence, and payload-change evidence.
Executed-command reports also name the complete log path. The
timing object records whether evidence is required, was checked, passed, which
reports were inspected, and any machine-detected failure signatures. The
`memory_initialization` object records every bound MIF, expected hierarchy,
mapped-instance count, supporting lines, and any missing, mis-hierarchied, or
width-truncated binding.

`frog.fpga_program.v1` additionally records board/device/project/top identity,
the selected artifact flow/report/materialization and their hashes, source and
snapshot SOF hashes, execution lock, structured discovery/program results,
every discovered cable, the selected USB-Blaster, strict Quartus success
markers, explicit separate UART status, remediation, and JTAG status.

Build/reload reports are written for executed Quartus commands, including
command, artifact, or timing failures; their pre-execution failures may return
without replacement output. Safe programming instead writes normalized FAIL
evidence once its trusted report root is available. Every dry-run writes nothing.

Safe programming never infers provenance from a path alone. It consumes the
current successful selector-bound report, independently rechecks the Issue #32
or #33 contract, and requires the current SOF hash to match every applicable
artifact/assembler record before cable discovery and again before programming.

## Source-Control And Retention Policy

`workdir/`, `db/`, `incremental_db/`, `output_files/`, `*.mif`, `*.sof`, and
Quartus local state remain ignored. A self-hosted workflow may retain the
normalized reports, log, vendor reports, materialization manifest, and SOF as
review artifacts according to runner policy, but they are never committed.

## ADC IP Materialization

The checked-in `frog_joystick_adc.qsys` and `build.yaml` ADC entry are source.
Before synthesis/full compile, the builder invokes Quartus 25.1 `qsys-generate`
in the fresh mirrored board directory and requires the generated QIP. Vendor
HDL/QIP stays below the generated project, and `reports/adc-ip.log` retains the
generation output. Dry-run does not invoke generation. The Qsys source is part
of source authentication and full-compile fingerprints include generated IP.
See [ADC integration](../de10_lite/joystick.md) for the manual-backup review.
