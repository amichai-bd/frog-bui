# Joystick X/Y And Pushbutton

FROG reads Arduino A0/A1 using the MAX 10 ADC and exposes raw 12-bit samples
to both CPU software and the existing UART host memory interface. The joystick
SW/button uses Arduino D2 with synchronized, debounced read-only status.

Start here for wiring and raw reads. Continue with the
[shared software input API](../../sw/platform-stack/platform-libraries.md#directional-input-joystick-and-keyboard),
[game controls](../../sw/programs.md), and
[GUI keyboard behavior](../../../tools/uart-gui/specs.md).
[Issue #267](https://github.com/amichai-bd/frog-bui/issues/267) tracks the complete
feature; its [validation and workflow record](joystick-validation.md) separates
automated results, live FPGA evidence, human acceptance and known limitations.

| Joystick pin | Meaning | DE10-Lite connection |
| --- | --- | --- |
| VCC / +5V label | Potentiometer supply | **3.3 V only**, regardless of the module label |
| GND | Common return | Board GND |
| VRx | Horizontal analog wiper | Arduino A0 / ADC_IN0 |
| VRy | Vertical analog wiper | Arduino A1 / ADC_IN1 |
| SW | Active-low pushbutton contact | Arduino digital D2 / FPGA AB7, with external 10k pull-up to 3.3 V |

## Pushbutton Wiring

D2 was unused before this extension: the source QSF assigned Arduino D0/AB5
and D1/AB6 to UART, and V10/W10 on the separate GPIO header to PS/2; no existing
port used AB7. The [Terasic manual, figure 3-18 and table 3-7](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/73/DE10_2D00_Lite_5F00_User_5F00_Manual.pdf#page=33)
maps **Arduino D2 / Arduino_IO2 to FPGA AB7**. Connect SW to the digital-header
socket marked **2**, adjacent to D1/TX and D3 (third contact counting from D0/RX).
Do not connect it to analog A2 or the separate GPIO[2] header signal.

With power off, build this connection using a 10 kOhm resistor:

```text
DE10-Lite 3.3 V ---- 10 kOhm ----+---- Arduino D2 (FPGA AB7)
                               |
                           joystick SW
                               |
                    switch closes when pressed
                               |
joystick GND ------------------+---- DE10-Lite GND (existing)
```

One resistor lead goes to board 3.3 V (the same supply as the joystick); the
other goes to the joined SW/D2 node. The resistor is a pull-up, not a series
resistor between SW and D2. Keep the existing common ground. Do not connect any
joystick lead or pull-up to 5 V. No additional pull-down is required. The QSF
also explicitly enables a weak pull-up on `JOYSTICK_SW_N` as a backup; the
external resistor is the physical wiring contract. Released SW should measure
about 3.3 V to GND; pressed SW should measure near 0 V (about 0.33 mA through
the external resistor). Check these voltages before the eventual button test.

Unlike the board's hardware-debounced KEY switches, this external switch is
filtered in `frog_joystick_button`. Two preserved receiver flops synchronize
SW into 25 MHz, then 250000 consecutive opposite samples qualify either edge
(10 ms plus synchronization). A bounce back to the current level clears the
counter. Short taps may intentionally be rejected; this is a level API with
no interrupt, event queue, or software debounce requirement.

## Wiring And Raw Values

Keep the verified wiring: joystick GND to board GND, joystick supply to board
3.3 V despite the module's +5V label, VRx to A0/ADC_IN0 and VRy to A1/ADC_IN1.
The board routes these to ADC1 channels 1 and 2 respectively. ADC channel zero
is not Arduino A0. These dedicated analog connections do not become digital
top-level ports or LVTTL QSF assignments.

The [Terasic manual, section 3.7](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/73/DE10_2D00_Lite_5F00_User_5F00_Manual.pdf#page=35)
describes the board's analog front end: it scales a 5 V Arduino input range
to the ADC's 2.5 V range. Consequently, a 3.3 V powered joystick need not reach
4095 or center at 2048. With the configured internal 2.5 V reference, an ideal
estimate is `raw = header_voltage * 4096 / 5`. Using the measured voltages,
expect roughly X center 1354, Y center 1363, left/up near zero, right about
2753 and down about 2785. These are estimates, not accuracy limits; measure
actual center/endpoints when adopting a different joystick.

The accepted hardware profile uses centers X=1350 and Y=1360, with a
450-count dead zone in `frog_joystick_direction()`. Both offsets must have
magnitude below 450 to return CENTER; otherwise the dominant axis supplies
LEFT/RIGHT/UP/DOWN, with X winning an exact tie. Raw MMIO remains unscaled.

## Architecture And Register Contract

`frog_de10_joystick` derives a 10 MHz ADC clock from the physical 50 MHz
reference through ALTPLL. The generated modular ADC control core uses the
existing 25 MHz platform clock for command and response traffic.
`frog_joystick_sampler` alternates accepted channel-1/channel-2 commands and
retains tagged results in that same platform domain. `t_fpga_inputs.joystick_x`
and `.joystick_y` carry those results into `rv_memory_subsystem` and `rv_mmio`.

| Register | Address | Access | Value |
| --- | --- | --- | --- |
| JOYSTICK_X | `0x20000058` | RO | Zero-extended latest X sample, bits 11:0 |
| JOYSTICK_Y | `0x2000005c` | RO | Zero-extended latest Y sample, bits 11:0 |
| JOYSTICK_STATUS | `0x20000060` | RO | Bit 0: 1 pressed, 0 released; bits 31:1 zero |

`cfg/memory_map.yaml` owns the addresses and masks; the builder regenerates
`rv_pkg.sv`, `memory_map.h`, and linker provenance. No generated address constant
is hand-edited. Reads have no side effects; every write mask is ignored. CPU
and live host/debug paths retain their existing independent response timing.
Each axis updates independently; two reads do not provide an atomic pair.
Reset and PLL lock loss clear the samples until new conversions complete.

Software includes `<frog/mmio.h>` and calls `frog_joystick_x_read()` or
`frog_joystick_y_read()`. Each returns a masked `uint32_t` raw count without
scaling, calibration, interrupt, or UART protocol extension.
`frog_joystick_button_pressed()` returns a `uint32_t` 0 or 1 from one volatile
status read. Reads do not clear it; all CPU/host writes are ignored. Reset
reports released until a held switch qualifies again. The button is independent
of ADC PLL lock and cannot reset the CPU or stop X/Y sampling.

## IP Source And Manual-Experiment Review

The inspected backup is `f47a253fc6bff0cd0a3df751ec2fd5e41337e902`.
Only its ADC Qsys configuration and ADC synthesis wrappers were used as
integration evidence; none of its older platform files were restored.

The old University Program `altera_up_avalon_adv_adc.v` connects scalar
`adc_pll_clk` to ALTPLL's five-bit `clk` output. That is the source of the
reported width warning, rather than the board-level CH0/CH1 instantiation.
Inspection also found a fixed 10000 ps input period despite the 50 MHz
reference, a duplicate `MAX10_PLL_MULTIPLY_BY` assignment where divide-by was
intended, and defective PLL parameter substitution in the installed University
Program generator. Those defects make wholesale reuse inappropriate.

FROG instead uses Intel's documented
[ADC control core only variant](https://www.intel.com/content/www/us/en/docs/programmable/683596/22-1/configuration-4-adc-control-core-only.html).
The hand-owned wrapper specifies 20000 ps, multiply 1/divide 5, connects a
five-bit PLL bus and selects C0 explicitly. Vendor HDL is not patched and
warnings are not suppressed. The ADC IP enables exactly channels 1/2, 1 MSPS
conversion configuration, and a 10 MHz input clock. Conversion overhead means
software must not assume precisely 500 ksample/s per axis.

The FPGA-MAFIA reference inspected was
[`source/big_core/big_core_cr_mem.sv` at d694de2](https://github.com/FPGA-MAFIA/fpga_mafia/blob/d694de2661d5835d7c1a8f1dd89e634b9aa39d36/source/big_core/big_core_cr_mem.sv).
Its software-visible joystick role informed the comparison only; FROG keeps
its own typed input, generated map, and independent CPU/host MMIO architecture.

Source includes the small `frog_joystick_adc.qsys`, FROG wrappers, and
`build.yaml`/QSF/SDC changes. The backup's generated HDL, QIP, SOPCINFO, simulation
stubs, reports, HTML, block symbols and Quartus databases are rejected as
committed source. Quartus 25.1 `qsys-generate` produces the HDL/QIP under each
fresh builder materialization. `build.yaml` declares the source, version and
output paths. Generation uses a bounded process-tree timeout, retains
`reports/adc-ip.log`, and fails if the tool, generation, or required QIP is
missing. The Qsys source is included in materialization/source authentication;
generated IP files are included in the full project's fingerprint for reload
and programming. A clean checkout needs the installed vendor IP catalog,
not files from a prior GUI session.

## Build And Quartus Validation

From the repository root in PowerShell, using this machine's installation:

```powershell
$env:PATH = 'C:\altera_lite\25.1std\quartus\bin64;' + $env:PATH
python tools/build/frog_builder.py -memory_map_check
python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome -software_toolchain wsl
```

The builder finds `qsys-generate` on PATH or beside the selected Quartus
installation under `quartus/sopc_builder/bin`. Both synthesis and full compile
generate IP and all software MIFs before invoking Quartus. A synthesis-only
check uses `-quartus_synth` with the same selector/backend options. Do not run
Quartus directly against the source QSF, which intentionally references generated
IP and MIFs. Add `-dry_run` for a write-free source/plan check.

Open the materialized project at
`workdir/fpga/rv_cpu/de10_lite/frog-welcome/quartus_full_compile/project/src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite.qpf`
to inspect Compilation Report. Check Flow Summary/Fitter resource usage for
**one ADC block and one PLL**; Analysis & Synthesis hierarchy must retain
`u_frog_de10_joystick`. Check TimeQuest Clocks for 50, 25, and 10 MHz, and the
builder's nonnegative setup/hold/recovery/removal/pulse-width results. Review
the ADC pin usage, absence of the old PLL width warning, and all ten initialized
RAM bindings. ADC blocks must be nonzero even if the selected software does
not call the API, because the live host MMIO path also consumes the samples.

## Physical Acceptance

X/Y/SW and the game controls were physically accepted by the human on
2026-09-07. The [validation record](joystick-validation.md) preserves the actual
readouts and distinguishes earlier build-only checkpoints. For a new board,
use a successful current full compile through the authenticated flow below.
The older X/Y-only bitstream cannot read SW. Disconnect the GUI before using
the CLI so only one process owns the UART port:

```powershell
python tools/build/frog_builder.py -safe_program -selector frog-welcome
$joystickPort = 'COM5' # replace if this board enumerates on another UART port
python tools/uart_ctrl/uart_ctrl.py --port $joystickPort ping
python tools/uart_ctrl/uart_ctrl.py --port $joystickPort burst-read 0x20000058 3
```

Repeat the burst read at center, left, right, up, down, and diagonals. Expect
left/up to decrease their respective readings and right/down to increase them;
the other axis should remain near center for a single-axis movement. Upper
20 bits must be zero. Verify repeated reads change with movement while the
CPU and welcome display keep running. Small center jitter is normal.

Press/release board KEY0 and confirm the welcome program restarts and readings
resume. Toggle board switches, use the existing PS/2 keyboard and UART controls,
and verify VGA/LED/HEX behavior remains available. These are manual acceptance
steps; a successful build alone does not prove their physical results.

The three burst words are X, Y, status in that order. At each center, endpoint,
and diagonal position, press and hold SW for at least 50 ms, read again, release
for at least 50 ms, and repeat. Status must be exactly 1 held and 0 released;
X/Y must continue to track movement while SW is held. Repeat at least ten
press/release cycles. Small mechanical X/Y shifts while pressing are normal.
Hold SW across KEY0 reset: the system restarts, status requalifies to 1 after
10 ms plus synchronization, and axis sampling resumes. Release returns 0.
Read all three while the welcome display runs; no CPU halt is necessary.
Consecutive words are live reads, not an atomic three-value snapshot.

## Software And Game Quick Test

Raw ADC -> `frog_joystick_x_read()/y_read()` ->
`frog_joystick_direction()` -> `frog_directional_input_direction()` ->
application rules. The joystick driver owns the dead zone; the shared helper
chooses keyboard priority for the current update. See the
[adoption example](../../sw/platform-stack/platform-libraries.md#directional-input-joystick-and-keyboard).

Start the local GUI with `run_gui.cmd`, connect to COM5, choose Games and Play.
The normal acknowledged software loader rebuilds the selected game; no separate
keyboard/joystick build selection is needed on the joystick-enabled FPGA.
Click **Click here to activate laptop controls** before using laptop keys.

- **Snake:** Enter or joystick click starts; WASD or tilt steers; P or click
  pauses/resumes; R or click after game over restarts; Q quits. Center the stick
  to test keyboard-only play, then alternate both sources. Keyboard direction
  wins the current update; Snake alone prevents immediate reversal.
- **Tic-Tac-Toe:** Enter, two names and a rounds count using the keyboard.
  The cursor begins at 5. Tilt moves one adjacent cell with clamped edges;
  hold does not repeat. Rest at CENTER for 100 ms before the next excursion.
  Check 2 -> 5 -> 8 and 6 -> 5 -> 4 with a separate recenter for each step.
  Click selects an open cell; digits 1-9 still select directly and win a
  simultaneous click. Each occupied cell contains one centered X/O.
- **Laptop layout check:** English text/case is retained. Under Hebrew layout,
  non-ASCII letter events fall back to their English physical KeyA-KeyZ position;
  this is not Hebrew/Unicode text entry. Enter, Space and digits already had
  layout-independent values. Clicking outside stops game forwarding and leaves
  normal browser fields editable. See the [input audit](../../../tools/uart-gui/input-regression-audit.md).
- **Tetris:** `tetris-game` remains keyboard-only: Enter, A/D, W, held S,
  Space, P, R, Q. The shared API does not automatically alter applications
  that have not adopted it.
