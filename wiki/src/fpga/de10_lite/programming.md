# DE10-Lite Safe Programming Contract

The Python builder owns DE10-Lite JTAG programming. It accepts no arbitrary SOF
argument and never searches checked-in or vendor output directories.

## Commands

The direct automation command is:

```text
python tools/build/frog_builder.py -safe_program -selector fpga-demo
```

The equivalent friendly command is:

```text
frog-build -ip frog_cpu -fpga program -test fpga-demo
```

The friendly form only resolves to the direct builder action. Its `-dry_run`
mode prints that mapping and never invokes the programming backend.

Direct options are:

| Option | Contract |
| --- | --- |
| `-selector <image>` | Must name a registered software image; default `frog-welcome`. |
| `-artifact_flow auto\|full\|reload` | `auto` prefers any declared reload root and otherwise selects full compile. An invalid selected artifact fails; there is no silent fallback. |
| `-base_selector <image>` | For a reload artifact, authenticate the recorded fitted base against this registered selector; default is the target selector. |
| `-quartus_pgm <path-or-name>` | Optional absolute, repository-relative, or PATH-resolved executable. |
| `-cable <name-or-index>` | Required only when discovery finds multiple USB-Blasters; it must match exactly. |
| `-dry_run` | Write-free plan validation; does not inspect hardware or claim an artifact/programming pass. |
| `-json` | Emits normalized `frog.fpga_program.v1` JSON. |

`-software_toolchain` is rejected for programming. The selected SOF must
already be produced by a successful builder-owned full compile or MIF reload.

## Artifact Selection And Provenance

For selector `<image>`, programming accepts only one of these exact paths:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/quartus_full_compile/project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.sof
workdir/fpga/rv_cpu/de10_lite/<image>/mif_reload/project/src/fpga/rv_cpu/de10_lite/output_files/frog_cpu_de10_lite.sof
```

There is no CLI/API parameter for a SOF path. In particular,
`src/fpga/**/output_files/*.sof` and other ad hoc files are prohibited.

Before `quartus_pgm -l` or any board operation, the action:

1. validates the checked-in board/device/project/top, generated root, selector,
   and `safe_program` configuration in `build.yaml`;
2. loads the current target source report, materialization mapping, and any explicit fitted-base identity;
3. requires successful status, clean native tool exits, and the exact
   `frog_cpu_de10_lite` artifact paths;
4. reuses the Issue #32 full-compile compatibility verifier, including source,
   complete project/database, required-artifact, timing, and ten-RAM-binding
   fingerprints;
5. for reload, also requires the Issue #33 passing base-compatibility and exact recorded base selector,
   database/assembler command evidence, memory-initialization evidence, current
   zero-error assembler report, reload materialization, and SOF hashes;
6. validates the current registered generated software-image manifest and its
   equality with the artifact materialization;
7. re-hashes every required output and rejects missing, truncated, stale,
   substituted, linked/reparse, escaped, or source-tree artifacts.

The action acquires a same-selector programming lock before invalidating stale
output. It records SHA-256 for the selected SOF, source artifact report, and
materialization manifest, then copies those authenticated bytes once into a
private `safe_program/authenticated/` snapshot. The copy must hash identically
while the source evidence remains unchanged. After cable discovery it re-hashes
the source evidence and snapshot before forming the program command. Quartus
reads only this locked snapshot, so a concurrent full/reload build cannot swap
the programmed bytes. Any mismatch aborts before programming.

## Tool And Cable Resolution

`quartus_pgm` is resolved before snapshot creation, cable discovery, or vendor
execution. Supported forms are:

- an absolute executable path;
- a repository-relative path, including a builder-managed path below
  `workdir/build/`; or
- a name resolved through `PATH`.

A missing path, PATH miss, or resolution to a non-file is an operational
failure with install/PATH remediation.

Cable discovery uses the resolved executable with `-l`. Only entries whose
reported identity contains `USB-Blaster` are candidates. Zero candidates
fails. More than one candidate fails unless `-cable` selects one exact name or
index. Programming never assumes cable 1 merely because a cable is present.

## Programming And PASS Evidence

The selected command is equivalent to:

```text
quartus_pgm -c <discovered-index> -m JTAG -o p;<absolute-authenticated-snapshot>
```

JTAG programming is PASS only when all of the following are true:

- the contained command exits zero without timeout or process-cleanup failure;
- the private programmed snapshot SHA-256 remains unchanged before, during,
  and after the command;
- output contains the Quartus Programmer success banner;
- output contains `100% (successful)`, or both `Configuration succeeded -- <N> device(s) configured` and `Successfully performed operation(s)`; and
- output contains no error or failure signature.

A zero exit alone is never PASS. Missing proof, ambiguous output, failed
execution, or stale evidence produces `status: failed`.

## Reports And Stale-Evidence Safety

A real attempt first invalidates only:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/safe_program/
```

Symlink/reparse or generated-root escape checks run before recursive removal.
An exclusive `.safe_program.lock` beside the flow root rejects overlapping
same-selector attempts; a proven-stale generated lock requires explicit
operator removal. An early failure cannot leave a previous PASS current.

A real attempt may write:

```text
workdir/fpga/rv_cpu/de10_lite/<image>/safe_program/
  authenticated/frog_cpu_de10_lite.sof
  reports/safe_program.json
  reports/safe_program.md
  reports/safe_program.log
```

The JSON records schema/target/selector, board/device/project/top, selected
artifact flow/report/materialization and their hashes, source SOF and private
snapshot paths/sizes/hashes, execution lock, resolved `quartus_pgm`, discovered
and selected cable, structured discovery/program return/timeout/cleanup/output
evidence, verification booleans, explicit `uart_sanity: not_run`,
status/reason/remediation, and written paths. The snapshot is generated
evidence, not another source of truth; these files and all SOFs remain ignored.

Pre-discovery failures return normalized diagnostics after invalidating stale
programming output. Once the checked-in target can produce a safe report root,
artifact and tool-resolution failures write replacement FAIL evidence there;
an invalid target/root cannot manufacture status at an untrusted location.

## Dry Run, UART, And Acceptance

Direct dry-run validates checked-in identity, selector, declared paths, report
locations, and discovery/program command shapes. It writes nothing, requires no
Quartus install or board, reports `status: planned`, and is not artifact or
hardware evidence.

UART is a separate post-program sanity check. A successful JTAG report means
only `JTAG PROGRAMMING PASS`. When a USB-UART port is available, run the
documented UART `ping` and report `UART SANITY PASS` or `UART SANITY FAIL`
separately. Neither result may overwrite or imply the other.

Portable validation is:

```text
python -m unittest tools.build.test_quartus_flow -v
python tools/build/frog_builder.py -safe_program -selector fpga-demo -dry_run -json
python tools/build/frog_builder.py -ip frog_cpu -fpga program -test fpga-demo -dry_run -json
```

Real acceptance must use the new builder action, retain the normalized report
and log, and record the exact source SOF and programmed-snapshot paths/SHA-256,
resolved tool, USB-Blaster identity, command/result, JTAG verdict, and separate
UART verdict. If Quartus,
a compatible builder artifact, or physical hardware is unavailable, record the
exact blocker and never claim PASS.
