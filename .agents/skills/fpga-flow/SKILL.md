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

## Conflict Handling

If this skill, `wiki/src/fpga/BKM-fpga.md`, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the builder-owned FPGA command and record command and result, or document
  the exact licensed-tool/board blocker.
- Do not commit SOF/MIF outputs, Quartus databases, or generated reports.
