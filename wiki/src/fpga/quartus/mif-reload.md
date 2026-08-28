# Quartus MIF-Reload Contract

The builder-owned MIF-reload action refreshes the initialized IMEM, DMEM, VGA
text, and VGA font contents in an already fitted DE10-Lite design. It is the
software-only iteration path: it preserves placement and timing from a proven
full compile, updates the fitted memory database, and assembles a fresh SOF.
It does not program a board.

Intel defines this flow as updating all RAM atoms from their MIF/HEX inputs and
then running the Assembler to create new programming files. See Intel's
[Update Memory Initialization File command](https://www.intel.com/content/www/us/en/programmable/quartushelp/18.0/design/med/med_com_update_mif.htm).

## Commands And Ownership

The direct automation command is:

```text
python tools/build/frog_builder.py -mif_reload -selector fpga-demo
```

To put a different target image into an explicitly selected compatible fit:

```text
python tools/build/frog_builder.py -mif_reload -selector snake-game -base_selector fpga-demo
```

The equivalent friendly command is:

```text
frog-build -ip frog_cpu -fpga reload -test fpga-demo
```

Both forms accept `-software_toolchain native|wsl`; WSL changes only the
RISC-V GCC/binutils image build. Native Windows Quartus owns database update
and assembly. A real action requires `quartus_cdb` and `quartus_asm` on
`runner:self-hosted`. Licensed Quartus is required, but a physical board is
not.

## Explicit Compatible-Base Rule

A real reload for target selector `<image>` defaults to this base:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/quartus_full_compile/
```

The base must be a successful current `-quartus_full_compile` result. The
optional `-base_selector <base>` explicitly chooses another registered
selector's fit; for example, Snake may reuse a current `fpga-demo` fit because
only initialized memories change. The target selector continues to own the new
software manifest, reload output root, report, materialization, and SOF. The
builder never guesses a base, accepts an arbitrary SOF, or searches vendor
output directories.

Software sources and their generated MIF payloads may change between the base
compile and reload. Structural inputs may not. Compatibility checks require:

- a valid `frog.quartus_flow.v1` base report with successful tool exit, timing,
  and all ten RAM bindings;
- a valid `frog.quartus_materialization.v1` record for the selected base selector,
  project, and full-compile flow;
- the same checked-in board manifest, QPF, QSF, SDC, every QSF RTL source, and
  every recursively included SystemVerilog header, verified by SHA-256;
- the same declared memory-init bindings and the recorded base MIF files at
  their exact materialized paths and hashes;
- every required map/fit/timing/flow report and the base SOF at the paths named
  by the successful report.
- deterministic recursive content fingerprints for the complete generated
  project and fitted `db/` tree. Every required artifact's current SHA-256 must
  match post-compile evidence, and the builder independently re-parses the
  current timing and RAM Summary reports rather than trusting stored booleans.

Quartus may rewrite the copied QSF after compilation. Compatibility accepts
only the recorded pre-tool QSF plus the two known vendor-managed assignments
for `LAST_QUARTUS_VERSION` and `RESERVE_ALL_UNUSED_PINS_NO_OUTPUT_GND`; any
other post-tool QSF addition or edit requires a new full compile.

A missing report, stale source, changed binding, substituted file, crossed
hierarchy, missing database input, or mismatched recorded base selector is
incompatible. The remediation is to run a new full compile for the selected
base; reload never
weakens the compatibility gate.

## Image And Memory Binding

The action builds the selected registered software image through the existing
`frog.generated_software_image.v1` contract. It requires the selector,
toolchain backend, canonical memory-map schema/hash/regions, repository path
containment, and SHA-256 for every generated memory artifact to match. Each
staged copy is re-hashed against that manifest, and the manifest plus all ten
bound files are checked again immediately before `quartus_cdb`.

One generated image supplies four word-wide MIFs. IMEM and DMEM remain
word-wide. The builder deterministically derives four little-endian byte lanes
for VGA text and four for VGA font, yielding ten bound MIF inputs in total. The
reload consumes the binding names and hierarchy contract from
`src/fpga/rv_cpu/de10_lite/build.yaml`; it introduces no addresses, memory-map
parser, or alternate source of truth.

## Isolated Execution

Reload never mutates its full-compile evidence. It first invalidates only:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/mif_reload/
```

After compatibility passes, the builder rejects links/reparse entries in the
base project, copies the complete fitted project/database into that isolated
root, and verifies that the isolated copy has the authenticated recursive
project fingerprint before changing it. It replaces all declared bound MIFs and
writes `frog.mif_reload_materialization.v1`. Before invoking Quartus it removes
the copied assembler report and SOF so an early command failure cannot pass
from a stale base artifact.

The native commands run from the copied board project directory in order:

```text
quartus_cdb frog_cpu_de10_lite --update_mif --rev=frog_cpu_de10_lite
quartus_asm frog_cpu_de10_lite --rev=frog_cpu_de10_lite
```

Assembler runs only after a clean database update. A nonzero exit, timeout,
missing-MIF diagnostic, zero-initialization fallback, missing output, or changed
bound MIF after staging fails the action. The `quartus_cdb` output must contain
exactly ten unique affirmative
`Info (39025): Processed Memory Initialization File ...` records that map
one-to-one to the declared project-relative bindings. Warnings, generic path
mentions, duplicates, extras, or an omitted binding fail before assembly even
when the tool exits zero.

## Success And False-PASS Gates

Success requires both commands, a nonempty `frog_cpu_de10_lite.asm.rpt` whose
Assembler Status is Successful and whose vendor summary records zero errors,
and a newly created `frog_cpu_de10_lite.sof` of at least 1024 bytes. The
normalized report records base compatibility, structural/project/database
fingerprints, required-artifact hashes, base/new SOF hashes and sizes, whether
the bound payload changed, per-command exits/timeouts/output tails, exact bound
MIF processing evidence, assembler evidence, artifacts, and written paths.

When any bound MIF hash changes, the reassembled SOF hash must differ from the
base SOF hash. Equality is a hard failure: it detects a command that returned
zero without actually incorporating changed memory data. When payload hashes
are identical, an identical deterministic SOF is allowed, but it must still be
freshly produced after stale-output removal.

## Programming Handoff

Issue #33 stops at the generated SOF and never invokes `quartus_pgm`, discovers
hardware, or changes board state. The
[safe programming action](../de10_lite/programming.md) may consume a reload
artifact only when `reports/mif_reload.json` is successful for
the requested selector, `base_compatibility.ok`,
`memory_initialization.ok`, and `assembler.ok` are true, and the current SOF
SHA-256 equals both `artifacts.frog_cpu_de10_lite.sof.sha256` and
`assembler.sof_sha256`. Otherwise it must request a new full compile/reload.

Generated evidence is written below:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/mif_reload/
  materialization.json
  project/src/fpga/rv_cpu/de10_lite/mif/
  project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.asm.rpt
  project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.sof
  reports/mif_reload.json
  reports/mif_reload.md
  reports/mif_reload.log
```

All are ignored generated output and must not be committed.

## Dry Run And Validation

Direct `-dry_run` is write-free. It validates the board/target/base-selector
contract, stable explicit base path, required output paths, and both command shapes
without requiring tools or claiming the base was inspected. Real execution is
the authoritative compatibility and vendor-tool check.

Focused validation is:

```text
python -m unittest tools.build.test_quartus_flow -v
python tools/build/frog_builder.py -mif_reload -selector fpga-demo -dry_run -json
```

A real self-hosted validation first produces the matching full compile, then
runs the non-dry reload and retains both normalized reports plus vendor output.
