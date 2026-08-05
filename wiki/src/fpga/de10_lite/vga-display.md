# DE10-Lite VGA Display Handoff

## TLDR

Issue #24 supplies synthesizable 640x480 text-display RTL and text/font memory
artifacts. Later DE10-Lite work must provide the 25 MHz clock, bind the VGA
record to board pins, and prove the result through builder-owned FPGA flows.

## RTL Boundary

`rv_memory_subsystem` requires `clk_25MHz` in addition to the CPU `clk` and
publishes `t_vga_outputs`:

| Signal | Contract |
| --- | --- |
| `hs`, `vs` | Active-low 640x480 timing inside an 800x525 raster. |
| `r`, `g`, `b` | Four bits per channel; zero during blanking. |

The reset is synchronous within each domain. The later board top must deliver
reset to both the CPU and pixel domains and must not gate the pixel clock in
ordinary operation.

## Clock And Pin Handoff

Issue #32 owns a declared PLL wrapper that derives 25 MHz from the DE10-Lite
50 MHz reference. Issue #31 owns top-level wiring and pin assignments. Those
changes must preserve the `t_vga_outputs` field widths/polarity rather than
recreating timing in the board wrapper.

No pin assignment, vendor IP output, or Quartus project database is added by
Issue #24.

## Memory Image Handoff

The standard software-image selector generates four memory MIFs:

- IMEM and DMEM;
- VGA text (4096 bytes); and
- VGA font (4096 bytes).

FPGA targets that initialize display RAM must select the text/font MIFs from
the same `frog.generated_software_image.v1` manifest as IMEM/DMEM. They must
not mix memory artifacts from separate builds. MIF binding/reload behavior is
owned by Issue #33 and stays behind the Python builder.

## Validation Ladder

Issue #24 acceptance stops at builder `-vga_smoke`, which proves the RTL
memory, pixel, sync, and status behavior without licensed tools. Later
self-hosted validation adds, in order: synthesis, full compile, MIF reload,
programming, and board-visible acceptance. Generated SOF/MIF/report/database
outputs remain ignored artifacts.
