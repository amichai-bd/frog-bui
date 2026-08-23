# FPGA Command Guide

Use this page when you know what you want to do with the DE10-Lite board but
do not yet know which FROG command to run. The short version is: a **full
compile** builds a new SOF, a **MIF reload** puts new software into a new SOF,
**program** sends an existing SOF to the board over JTAG, and UART
**load-image** replaces the running CPU software without changing the FPGA
configuration.

The technical contracts remain in the [FPGA BKM](BKM-fpga.md),
[Quartus specifications](quartus/README.md), and
[safe-programming specification](de10_lite/programming.md).

## Usage

Run commands from the repository root. The friendly FPGA build scripts are
located at `cfg/bin/frog-build.cmd` on Windows and `cfg/bin/frog-build` on
Linux or WSL. They call the Python builder at `tools/build/frog_builder.py`.

```powershell
cfg\bin\frog-build.cmd -ip frog_cpu <operation> -selector <image> [flags]
```

The UART image-loading scripts are located at `cfg/bin/frog-uart-ctrl.cmd` on
Windows and `cfg/bin/frog-uart-ctrl` on Linux or WSL.

```powershell
cfg\bin\frog-uart-ctrl.cmd [global flags] load-image [image flags]
```

On Linux or WSL, replace each `.cmd` path with its slash-form script path. If
`cfg/bin` is on `PATH`, the short names `frog-build` and `frog-uart-ctrl` are
equivalent. Display command-line help with:

```powershell
cfg\bin\frog-build.cmd --help
cfg\bin\frog-uart-ctrl.cmd --help
cfg\bin\frog-uart-ctrl.cmd load-image --help
```

### Flags

| Flag | Description | Stage |
| :--- | :--- | :--- |
| `-ip frog_cpu` | **Required for friendly build commands.** Selects the FROG CPU/platform configuration. `rv_cpu` is also accepted. | All friendly FPGA/software stages |
| `-selector <image>` | **Required for recommended commands.** Selects the registered software image, for example `fpga-demo`. The older `-test <image>` spelling remains supported. | All FPGA/software stages |
| `-software_image` | Builds the selected C software, manifest, and MIF files only; it creates no SOF and touches no board. | `software` |
| `-fpga synth` | Runs FPGA analysis and synthesis, but creates no final SOF and does not program the board. | `synth` |
| `-fpga full` | Builds software and runs a complete Quartus compile to create a new SOF; it does not program the board. Alias: `-fpga full-compile`. | `full` |
| `-fpga reload` | Rebuilds software and updates an existing same-selector fitted design to create a new SOF; it does not program the board. Alias: `-fpga mif-reload`. | `reload` |
| `-fpga program` | Programs an existing authenticated same-selector SOF over USB-Blaster JTAG; it performs no compile. Alias: `-fpga safe-program`. | `program` |
| `-artifact_flow auto\|full\|reload` | Chooses which authenticated SOF source programming may use. Default `auto` selects declared reload output when present, otherwise full-compile output; invalid selected evidence fails without fallback. | `program` |
| `-cable <name-or-index>` | Selects one USB-Blaster when discovery finds more than one. This is not the UART port. | `program` |
| `-quartus_pgm <path-or-name>` | Overrides the Quartus Programmer executable. Normal Quartus installations do not need this flag. | `program` |
| `-software_toolchain native\|wsl` | Selects the RISC-V software toolchain environment. Default: `native`. Programming rejects this flag because it consumes existing output. | `software`, `synth`, `full`, `reload` |
| `-dry_run` or `--dry-run` | Prints or validates the planned command without running compilation or touching hardware. | Any builder stage |
| `-json` or `--json` | Emits machine-readable command resolution, plan, or result data. | Any builder stage |
| `--port <port>` | **Required for live UART commands.** Selects the USB-UART serial port, such as `COM4` or `/dev/ttyUSB0`. | UART `load-image` |
| `--image-manifest <path>` | Recommended UART input; loads all regions declared by a successful builder-generated image manifest. | UART `load-image` |
| `--imem <path>` / `--dmem <path>` | Advanced UART alternative to a manifest. At least one must be present when no manifest is supplied. | UART `load-image` |
| `--baud <rate>` | Sets the UART baud rate. Default: `115200`. | UART `load-image` |
| `--timeout <seconds>` | Sets the positive response timeout for each UART exchange. Default: `1.0`. | UART `load-image` |

The [complete flag glossary](#flag-glossary) below documents backward-compatible
direct actions, defaults, restrictions, and advanced UART flags.

### Examples

```powershell
# Build a new SOF after changing RTL; this does not program the board.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga full -selector fpga-demo

# Program the authenticated SOF created by the full compile.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow full

# Build only the selected C software image and its MIF files.
cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo

# Put changed software into a new SOF using an existing fitted design.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga reload -selector fpga-demo

# Load a built image into the running FPGA over UART without creating a SOF.
cfg\bin\frog-uart-ctrl.cmd --port COM4 load-image --image-manifest workdir\build\software_images\fpga-demo\fpga-demo.image.json

# Inspect the friendly full-compile mapping without executing it.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga full -selector fpga-demo -dry_run
```

Examples use the currently registered `fpga-demo` software image. Replace it
with another registered selector when that is the image you want to build,
embed, reload, program, or send over UART. Keep the same selector through full
compile, reload, and program so the builder can authenticate the artifacts.

---

## What Do I Want To Do?

| I want to... | Run this flow | New software/MIF artifacts? | New SOF? | Changes the board now? | Transport |
| --- | --- | ---: | ---: | ---: | --- |
| Check FPGA mapping without a final SOF | `-fpga synth` | Yes | No | No | None |
| Build from RTL and create a new SOF | `-fpga full` | Yes | Yes | No | None |
| Compile only a C software image | `-software_image` | Yes | No | No | None |
| Put changed software into an already-fitted design | `-fpga reload` | Yes | Yes | No | None |
| Load an existing authenticated SOF onto the board | `-fpga program` | No | No | **Yes** | USB-Blaster JTAG |
| Replace the running CPU program without a new SOF | UART `load-image` | Uses an existing built image | No | **Yes, immediately** | USB-UART/debug |
| Inspect a plan without executing it | direct action plus `-dry_run` | No | No | No | None |

Neither full compile nor MIF reload programs the board. Programming does not
compile anything. UART image loading does not use Quartus or JTAG.

## Copy/Paste Cookbook

### A. I Changed RTL And Want To Run It On The Board

```powershell
# 1. Build a new SOF from RTL plus the selected software image.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga full -selector fpga-demo

# 2. Program that authenticated SOF over USB-Blaster JTAG.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow full
```

The first command also builds `fpga-demo`; a separate software-image command is
not required. The new SOF exists only as generated output after step 1. The
physical FPGA changes only in step 2.

```text
changed RTL + selected software
               |
               v
        full FPGA compile
               |
               v
            new SOF
               |
          USB-Blaster JTAG
               v
         physical FPGA board
```

### B. I Changed Only C Software And Want A New SOF

```powershell
# 1. Optional: build and inspect the software/MIF artifacts by themselves.
cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo

# 2. Rebuild the selected image, update the existing fitted design, and make a new SOF.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga reload -selector fpga-demo

# 3. Program the reload SOF over JTAG.
cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow reload
```

Step 1 is optional because the reload command automatically rebuilds and
validates the selected software image. Use step 1 when you want the standalone
ELF/MIF/image manifest first. Reload requires a successful, compatible **full
compile for the same selector**. If RTL, constraints, or the fitted project
changed, run cookbook A instead.

```text
same-selector fitted design + newly built MIF contents
                         |
                         v
                 MIF update + assemble
                         |
                         v
                      new SOF
                         |
                    JTAG program
                         v
                  physical FPGA
```

### C. I Changed Only C Software And Do Not Want A New Or Reprogrammed SOF

```powershell
# 1. Build the software image and its generated manifest/MIFs.
cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo

# 2. Replace CPU-visible memory over UART/debug, then reset the PC and resume.
cfg\bin\frog-uart-ctrl.cmd --port COM4 load-image --image-manifest workdir\build\software_images\fpga-demo\fpga-demo.image.json
```

Replace `COM4` with the actual USB-UART port. The FPGA must already be running
a compatible FROG design with the UART/debug transport connected. Step 2 halts
the CPU, writes the manifest's initialized regions, resets the PC, and resumes.
The running program changes immediately. FPGA configuration logic and the SOF
do not change.

```text
generated software image
          |
      USB-UART/debug
          v
running FPGA memory + CPU PC reset

No Quartus compile. No SOF. No JTAG programming.
```

### D. I Already Built A SOF And Only Want To Load It Onto The Board

```powershell
cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo
```

**No compile happens here.** The command accepts no arbitrary SOF path. It
authenticates the current same-selector full-compile or reload artifact, takes
an exact-hash private snapshot, discovers USB-Blaster, and programs through
JTAG. Use `-artifact_flow full` or `-artifact_flow reload` when you want to
require one source instead of the default `auto` selection.

## FPGA Tasks In Detail

### Analysis And Synthesis Only

1. **When should I use this?** Use it to check whether RTL maps into the FPGA
   and to inspect synthesis/resource evidence without waiting for a final SOF.
2. **Exact command:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga synth -selector fpga-demo
   ```

3. **What does it do?** It builds the selected software image, materializes the
   board project, and runs Quartus analysis/synthesis.
4. **What does it create or change?** It creates generated software/MIF and
   synthesis report artifacts. It does not create the final SOF, use JTAG or
   UART, or touch the physical board.
5. **What should I run next?** Run full compile when you need a programmable
   SOF.

### First-Time Or Full FPGA Build

1. **When should I use this?** Use it after changing RTL, FPGA constraints, or
   other structural project inputs, or whenever you need a completely new SOF.
2. **Exact command:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga full -selector fpga-demo
   ```

3. **What does it do?** It builds the selected software image, materializes the
   board project, and runs the complete Quartus map/fit/timing/assembler flow.
4. **What does it create or change?** It creates software/MIF artifacts,
   reports, a fitted database, and a new generated SOF. It does not use JTAG or
   UART and does not change the running board.
5. **What should I run next?** Program the same selector:

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow full
   ```

### Build Only A Software Image

1. **When should I use this?** Use it when you want the RISC-V ELF, binaries,
   MIFs, and generated image manifest without running Quartus.
2. **Exact command:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo
   ```

3. **What does it do?** It compiles the selector's C/assembly sources and
   creates the memory-image artifacts consumed by FPGA and UART flows.
4. **What does it create or change?** It writes below
   `workdir/build/software_images/fpga-demo/`. It creates no SOF, uses no JTAG
   or UART, and does not change the board.
5. **What should I run next?** Choose MIF reload when you want a new SOF, or
   UART `load-image` when you want to update an already-running board without a
   SOF.

The backward-compatible direct action remains:

```powershell
python tools\build\frog_builder.py -software_image -selector fpga-demo
```

### Put Different Software Into A New SOF With MIF Reload

1. **When should I use this?** Use it when only software or initialized memory
   changed and a compatible full compile already exists for the same selector.
2. **Exact command:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga reload -selector fpga-demo
   ```

3. **What does it do?** It rebuilds the software image, copies the compatible
   fitted project, runs `quartus_cdb --update_mif`, and runs `quartus_asm` to
   assemble a fresh SOF.
4. **What does it create or change?** It creates new software/MIF artifacts and
   a new SOF. It preserves the authenticated full-compile evidence, does not
   use JTAG or UART, and does not change the board.
5. **What should I run next?** Program the reload result:

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo -artifact_flow reload
   ```

### Program An Existing SOF

1. **When should I use this?** Use it when a successful builder-owned full
   compile or MIF reload already produced the SOF you want on the board.
2. **Exact command:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -fpga program -selector fpga-demo
   ```

3. **What does it do?** It authenticates the builder-owned SOF and report
   chain, discovers USB-Blaster, and invokes Quartus Programmer through JTAG.
4. **What does it create or change?** It creates programming evidence and
   changes the physical FPGA immediately. It creates no new software image or
   SOF, runs no compile, and does not use UART.
5. **What should I run next?** Check the board-visible behavior. UART `ping` is
   a separate sanity verdict if the FROG UART/debug transport is connected:

   ```powershell
   cfg\bin\frog-uart-ctrl.cmd --port COM4 ping
   ```

### Load A Different Software Image Over UART

1. **When should I use this?** Use it when a compatible FROG design is already
   running and you want a fast software-only update without creating or
   programming another SOF.
2. **Exact commands:**

   ```powershell
   cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo
   cfg\bin\frog-uart-ctrl.cmd --port COM4 load-image --image-manifest workdir\build\software_images\fpga-demo\fpga-demo.image.json
   ```

3. **What does it do?** The first command creates the image. The second halts
   the running CPU, sends initialized words through the UART/debug protocol,
   resets the PC, and resumes.
4. **What does it create or change?** The build creates software/MIF artifacts.
   The UART command changes CPU-visible memory and execution immediately. It
   creates no SOF, runs no Quartus command, and does not reconfigure FPGA logic
   over JTAG.
5. **What should I run next?** Observe the program. Run UART `ping` first when
   you need to confirm the port and transport before loading the image.

## Dry-Run: Inspect Without Executing

There are two useful dry-run levels:

- Friendly `-dry_run` prints the exact direct builder command to which the
  friendly command resolves. It does not validate the complete Quartus plan.
- Direct-action `-dry_run` validates selector, board, paths, expected artifacts,
  and vendor command shapes. It still writes nothing, invokes no compiler or
  Quartus executable, and touches no board.

Print a friendly mapping:

```powershell
cfg\bin\frog-build.cmd -ip frog_cpu -fpga full -selector fpga-demo -dry_run
```

Inspect complete hardware-free plans as JSON:

```powershell
python tools\build\frog_builder.py -software_image -selector fpga-demo -dry_run -json
python tools\build\frog_builder.py -quartus_full_compile -selector fpga-demo -dry_run -json
python tools\build\frog_builder.py -mif_reload -selector fpga-demo -dry_run -json
python tools\build\frog_builder.py -safe_program -selector fpga-demo -dry_run -json
```

Inspect UART packets without opening a serial port after a real software-image
build has created the manifest:

```powershell
cfg\bin\frog-uart-ctrl.cmd --dry-run --json load-image --image-manifest workdir\build\software_images\fpga-demo\fpga-demo.image.json
```

A successful dry-run means **the plan is valid**, not that Quartus ran, a SOF
exists, JTAG succeeded, UART transferred data, or the physical FPGA passed.

## Flag Glossary

### Friendly `frog-build` Flags

| Flag | Required? | Meaning, values, and example |
| --- | --- | --- |
| `-ip frog_cpu` | Yes in friendly commands | Selects the FROG CPU/platform configuration. `rv_cpu` is also accepted. It does not select a software image. Example: `-ip frog_cpu`. |
| `-fpga <flow>` | Yes for an FPGA action | `synth`, `full`, `reload`, or `program`. The descriptive aliases `full-compile`, `mif-reload`, and `safe-program` do the same thing. Example: `-fpga full`. |
| `-selector <name>` | Yes for friendly FPGA or software-image commands | Selects the registered software image, for example `fpga-demo`. Synth/full stage it for the FPGA build, full embeds it in the SOF, reload updates from it, and program finds its same-selector artifact. |
| `-test <name>` | Backward-compatible alias | In an FPGA command this means exactly the same thing as `-selector`; it selects the embedded/associated software image, **not an everyday test to execute**. Outside `-fpga`/`-software_image`, it selects a simulation/test action. Prefer `-selector` in new FPGA commands. |
| `-software_image` | Yes for build-only software intent | Builds the selected software and MIF artifacts only. Example: `-software_image -selector fpga-demo`. It does not create a SOF or touch hardware. |
| `-software_toolchain native\|wsl` | Optional for software-image, synth, full, or reload | `native` is the default. `wsl` runs only the RISC-V GCC/binutils software build in the default WSL distribution on Windows; Quartus still runs natively. Programming rejects this flag because it consumes an existing artifact. |
| `-dry_run` or `--dry-run` | Optional | On a friendly command, prints the resolved direct command without executing it. On a direct action, validates the full plan without writing or touching hardware. Example: `-fpga full ... -dry_run`. |
| `-json` or `--json` | Optional | Emits machine-readable JSON. Friendly dry-run reports command resolution; direct actions report the selected flow plan or result. |
| `-tag <text>` | Not accepted by FPGA actions | Labels bootstrap/host-check runs such as `-bootstrap -tag ci`. It has no effect on FPGA selectors or artifact paths, so do not add it to FPGA commands. |

### Programming-Specific Flags

These work on the friendly `-fpga program` form and on the direct
`-safe_program` action.

| Flag | Required? | Meaning, values, and example |
| --- | --- | --- |
| `-artifact_flow auto\|full\|reload` | Optional; default `auto` | Chooses which authenticated SOF evidence is allowed. `full` requires full-compile output; `reload` requires MIF-reload output. `auto` prefers a declared reload result, otherwise full. Invalid selected evidence fails; it never silently falls back. Example: `-artifact_flow reload`. |
| `-quartus_pgm <path-or-name>` | Optional | Selects the Quartus Programmer executable by absolute path, repository-relative path, or PATH name. Normal installations need no override. Example: `-quartus_pgm C:\intelFPGA_lite\quartus\bin64\quartus_pgm.exe`. |
| `-cable <name-or-index>` | Optional unless discovery is ambiguous | Selects an exact discovered USB-Blaster name or numeric index when more than one is present. Example: `-cable 2`. It is not a serial/UART port. |

There is intentionally no SOF-path flag. Safe programming accepts only the
builder-owned, same-selector SOF whose reports and hashes still pass.

### Direct Builder FPGA Flags And Actions

The friendly forms route to these backward-compatible automation actions:

| Direct action | Friendly equivalent | Result |
| --- | --- | --- |
| `-quartus_synth -selector <name>` | `-fpga synth -selector <name>` | Synthesis report; no final SOF or programming. |
| `-quartus_full_compile -selector <name>` | `-fpga full -selector <name>` | New SOF; no programming. |
| `-mif_reload -selector <name>` | `-fpga reload -selector <name>` | New SOF from updated MIFs; no programming. |
| `-safe_program -selector <name>` | `-fpga program -selector <name>` | Existing authenticated SOF programmed over JTAG; no compile. |
| `-software_image -selector <name>` | `-software_image -selector <name>` after `-ip frog_cpu` | Software/MIF artifacts only. |

Direct synth/full/reload/program actions use the board manifest's current
default when `-selector` is omitted; direct software-image uses `c-smoke`.
Defaults can change as board images evolve, so recommended commands always
state the selector explicitly.

### UART `load-image` Flags

Global UART flags must appear **before** `load-image`.

| Flag | Required? | Meaning, values, and example |
| --- | --- | --- |
| `--port <port>` | Required for live commands | USB-UART serial port, such as `COM4` or `/dev/ttyUSB0`. It is not USB-Blaster/JTAG. Omit it only with `--dry-run`. |
| `--baud <rate>` | Optional; default `115200` | UART baud rate. Change it only when the running FPGA transport uses a different rate. Example: `--baud 115200`. |
| `--timeout <seconds>` | Optional; default `1.0` | Positive finite response timeout for each exchange. Example: `--timeout 2`. |
| `--image-manifest <path>` | Recommended `load-image` input | Selects a successful builder-generated `frog.generated_software_image.v1` manifest. It loads all declared IMEM, DMEM, VGA-text, and VGA-font outputs that are present. Do not combine it with `--imem` or `--dmem`. |
| `--imem <path>` / `--dmem <path>` | Advanced alternative | Loads explicit initialized MIF files instead of a generated manifest. At least one is required when `--image-manifest` is absent. |
| `--cfg <path>` | Optional with explicit MIFs only | Memory-map YAML used to place explicit IMEM/DMEM words. Default: `cfg/memory_map.yaml`. The generated-manifest path carries and validates its own memory-map metadata. |
| `--dry-run` | Optional | Parses the selected image and prints exact UART packets without importing or opening serial hardware. It requires real image input files because it validates their contents. |
| `--json` | Optional | Emits one JSON result envelope for the UART plan or live transfer. |

## Common Mistakes And Recovery

| Symptom or mistake | What it means | What to do |
| --- | --- | --- |
| Running `program` after changing RTL | Program never compiles. | Run full compile first, then program with `-artifact_flow full`. |
| Reload says the base is missing or incompatible | Reload needs a successful current full compile for the same selector and unchanged structural inputs. | Run a new same-selector full compile. |
| Expecting reload to change the board | Reload creates a SOF only. | Run program with `-artifact_flow reload`. |
| Passing a downloaded or copied SOF path | Safe programming deliberately accepts no arbitrary SOF. | Reproduce it with the builder-owned full/reload flow and use its selector. |
| More than one USB-Blaster is found | JTAG cable selection is ambiguous. | Rerun program with the exact `-cable <name-or-index>`. |
| Confusing `-cable` with `--port` | They are different transports. | `-cable` selects USB-Blaster/JTAG; `--port` selects USB-UART. |
| Using `-software_toolchain wsl` and expecting Quartus in WSL | The flag changes only the RISC-V software compiler backend. | Install/run native Windows Quartus; keep WSL for GCC/binutils only. |
| Treating dry-run PASS as hardware PASS | Dry-run proves only the checked-in command/path contract. | Run the real licensed flow and retain reports; use the physical board for programming/UART acceptance. |
| UART `load-image` cannot find its manifest | Build-only software output does not exist or a different selector was built. | Run `-software_image -selector <same-name>` without dry-run, then use its `<selector>.image.json`. |
| UART global flag is rejected after `load-image` | Global flags precede the subcommand. | Put `--port`, `--dry-run`, and `--json` before `load-image`. |

All projects, MIFs, SOFs, reports, logs, and programming snapshots below
`workdir/` are generated output. Do not commit them.
