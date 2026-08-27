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
explicit compatible-base reload behind `-mif_reload`; programming and physical display
evidence remain separate.

## Interactive Demo Image

`fpga-demo` displays a FROG Math Game welcome/menu in black on white, then uses
the CPU-visible application UART selected by `SW9=1`. The CPU receives complete
answer lines from the UART RX FIFO, mirrors them on VGA, retries wrong answers,
and advances through six questions after correct answers. `q` returns to the
start menu. Correct answers run an LEDR0-to-LEDR9 chase; otherwise LEDR0 is the
waiting marker and LEDR8 is the toggling CPU-running heartbeat. Its VGA mode
line is live: synchronized debug mode displays `SW9=0: UART DEBUG`, and
terminal mode displays `SW9=1: UART TERMINAL`. No debug halt, host
memory write, or answer flag participates in this path. Its
`frog_demo_signature` value `0x46504741` means initialization completed; the
real UART transcript and board heartbeat are the physical acceptance evidence.

The standard builder also produces `mmio-basic`, `vga-pixel-smoke`, and
`console-demo`. All selectors publish IMEM, DMEM, VGA text, and VGA font MIFs
from one generated manifest. UART/debug remains the host load/control path in
`SW9=0`; `fpga-demo` uses the mode-isolated application terminal in `SW9=1`.
Issue #27 implements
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
