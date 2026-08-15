---
name: fpga-flow
description: >-
  Drive DE10-Lite FPGA flows through builder-owned synthesis, compile, MIF
  reload, programming, and stats. Use when an issue touches src/fpga/,
  tools/fpga/, or FPGA specs.
---

# FPGA Flow

## When To Use

- An issue creates or extends the board project under
  `src/fpga/rv_cpu/de10_lite/` or the wrappers under `tools/fpga/`.
- Synthesis, full compile, MIF reload, programming, pin/clock/reset, or
  statistics behavior changes.
- A board, programming, or report/artifact contract changes.

## Governing BKMs And Specs

Read before editing covered paths:

- `wiki/src/fpga/BKM-fpga.md` — FPGA philosophy and flow expectations.
- `wiki/src/fpga/de10_lite/` — board, pins, clocks/reset, and programming.
- `wiki/src/fpga/quartus/` — synthesis, full compile, MIF reload, and
  reports/artifacts.
- `wiki/devops/BKM-gh.md` — runner policy for licensed/board flows.
- `wiki/src/rtl/BKM-RTL.md` — authoritative naming for RTL interfaces consumed
  by board integration.

## Rules

1. Expose synthesis, full compile, MIF reload, programming, and statistics
   through the Python builder and `tools/fpga/` wrappers; do not create
   standalone Quartus-named user entrypoints.
2. Route board access, programming, and licensed Quartus checks to
   `runner:self-hosted` and justify it in the issue and PR.
3. Read pin, clock, and reset assignments from the board specs and `cfg/`, not
   from ad hoc per-flow constants.
4. Treat SOF/MIF files, Quartus databases, `output_files/`, and reports as
   generated output, not source.
5. Keep CPU-facing RTL ports and package fields aligned with the owning HAS/MAS
   and `wiki/src/rtl/BKM-RTL.md`; do not restate a competing FPGA-side signal
   naming convention.
6. VGA board integration supplies the declared 25 MHz pixel clock and binds
   `t_vga_outputs` without recreating scan timing. Select IMEM, DMEM, VGA text,
   and VGA font MIFs from one generated software-image manifest; keep PLL,
   pin, reload, and programming work behind their builder-owned targets.
7. Keep the DE10-Lite top ports, QSF pins, SDC clocks, and `build.yaml` aligned
   with `wiki/src/fpga/de10_lite/{board,pins,clocks-and-reset}.md`. UART and PS/2
   GPIO allocation is a board contract, not an ad hoc local wiring choice.
8. Run analysis/synthesis as `frog-build -ip frog_cpu -fpga synth -test
   <selector>` and full compile as `frog-build -ip frog_cpu -fpga full -test
   <selector>`. Direct automation uses `-quartus_synth` and
   `-quartus_full_compile`; never bypass those actions with an ad hoc vendor
   command.
9. Treat `workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/` as the generated
   flow root. Review `materialization.json`, `reports/<flow>.{json,md,log}`,
   vendor reports, and the full-compile SOF there; do not copy them into source.
10. Before every real attempt, invalidate the exact selector/flow root so an
    early failure cannot leave a previous PASS report or SOF as current evidence.
    Full-compile success requires a successful command, every declared output,
    and machine-checked timing evidence without an explicit timing failure or
    negative slack.
11. A dry-run is write-free contract evidence only. Real synthesis/full compile
    needs `quartus_map`/`quartus_sh` on `runner:self-hosted`; missing tools fail
    actionably. MIF staging belongs to Issue #32, including the per-instance
    binding needed by the base SOF. Post-fit memory-node discovery and reload
    compatibility remain Issue #33 scope.
12. On Windows, an Issue #32 synthesis/full-compile action may explicitly use
    `-software_toolchain wsl` for the complete RISC-V GCC/binutils image build;
    Quartus remains native. Require the successful generated-image manifest and
    matching MIF hashes at the handoff. Never treat WSL failure, partial output,
    or an existing image as a fallback PASS.

## Conflict Handling

If this skill, `wiki/src/fpga/BKM-fpga.md`, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the builder-owned FPGA command and record command and result, or document
  the exact licensed-tool/board blocker.
- Do not commit SOF/MIF outputs, Quartus databases, or generated reports.


## Canonical Memory-Map Rule

Validate board required memories, pixel clock, and generated-image provenance
against `tools.build.memory_map`. Preserve Issue #32 staging/synthesis behavior.
Future Issue #33 post-fit discovery/reload consumes the same model and manifest;
it must not add reload addresses, another parser, or a second source of truth.
