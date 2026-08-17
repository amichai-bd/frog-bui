# DE10-Lite VGA Display Handoff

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

Issue #31 owns the declared clock wrapper, portable 50-to-25 MHz
implementation, top-level wiring, reset release, and pin assignments. Issue #32
may materialize vendor PLL implementation details behind that stable wrapper
during the builder-owned Quartus flow. Both issues must preserve the
`t_vga_outputs` field widths/polarity rather than recreating timing in the board
wrapper.

No pin assignment, vendor IP output, or Quartus project database is added by
Issue #24.

## Memory Image Handoff

The standard software-image selector generates four memory MIFs:

- IMEM and DMEM;
- VGA text (4096 bytes); and
- VGA font (4096 bytes).

FPGA targets that initialize display RAM must select the text/font MIFs from
the same `frog.generated_software_image.v1` manifest as IMEM/DMEM. They must
not mix memory artifacts from separate builds. Issue #33 implements binding and
same-selector reload behind `-mif_reload`; programming and physical display
evidence remain separate.

## Issue #26 Demo Image Handoff

`fpga-demo` is the board-visible software selector reserved for the later
DE10-Lite flow. After initialization it displays `WHAT IS 2 + 2?` in black on
white, sets LEDR to waiting value `1`, and polls the readable LEDR mirror. A
UART/debug operator halts the CPU, writes up to four answer bytes at VGA row 10,
column 40 (`0x20001348`), writes LEDR answer-ready value `2`, and resumes. The
CPU acknowledges on VGA and sets LEDR to done value `0x155`. Its
`frog_demo_signature` value `0x46504741` means the wait state initialized; it
is not answer-completion or physical-board pass evidence.

The standard builder also produces `mmio-basic`, `vga-pixel-smoke`, and
`console-demo`. All selectors publish IMEM, DMEM, VGA text, and VGA font MIFs
from one generated manifest. UART/debug is only the host load/control path;
none of these programs implements a CPU UART terminal. Issue #27 implements
connected keyboard transport; `console-demo` keeps its deterministic
callback-fed scancodes so its software-image contract remains host-testable.

Issue #26 stops at hosted image builds. Issues #31-#35 still own the board top,
pins/clocks, Quartus build, MIF reload, safe programming, and physical
acceptance. No Issue #26 CI result should be described as FPGA execution.

## Validation Ladder

Issue #24 acceptance stops at builder `-vga_smoke`, which proves the RTL
memory, pixel, sync, and status behavior without licensed tools. Later
self-hosted validation adds, in order: synthesis, full compile, MIF reload,
programming, and board-visible acceptance. Generated SOF/MIF/report/database
outputs remain ignored artifacts.
