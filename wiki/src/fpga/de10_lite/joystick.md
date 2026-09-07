# Joystick X/Y And Pushbutton

FROG reads Arduino A0/A1 using the MAX 10 ADC and exposes raw 12-bit samples
to both CPU software and the existing UART host memory interface. The joystick
SW/button uses Arduino D2 with synchronized, debounced read-only status.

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
actual center/endpoints before implementing software calibration or a dead zone.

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
`frog_joystick_y_read()`. Each returns a masked `uint32_t` raw count. This task
adds no scaling, calibration, interrupt, or UART protocol extension.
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

The SW extension has not been programmed or physically tested. When programming
is separately authorized, use a successful current full compile through the
authenticated flow below. The older X/Y-only bitstream cannot read SW:

```powershell
python tools/build/frog_builder.py -safe_program -selector frog-welcome
$joystickPort = 'COM4' # replace with the connected FROG UART port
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
and verify VGA/LED/HEX behavior remains available. This task does not program
the board automatically or claim physical acceptance.

The three burst words are X, Y, status in that order. At each center, endpoint,
and diagonal position, press and hold SW for at least 50 ms, read again, release
for at least 50 ms, and repeat. Status must be exactly 1 held and 0 released;
X/Y must continue to track movement while SW is held. Repeat at least ten
press/release cycles. Small mechanical X/Y shifts while pressing are normal.
Hold SW across KEY0 reset: the system restarts, status requalifies to 1 after
10 ms plus synchronization, and axis sampling resumes. Release returns 0.
Read all three while the welcome display runs; no CPU halt is necessary.
Consecutive words are live reads, not an atomic three-value snapshot.

## X/Y Baseline Validation Evidence (2026-09-07)

- `python tools/build/frog_builder.py -memory_map_check`: pass; all generated
  consumers match the canonical YAML. Generator was run before validation.
- `python -m unittest discover -s tools/build -p 'test_*.py'`: 233 tests,
  successful with four environment-dependent skips. This includes canonical
  map, ADC generation success/failure, builder and Quartus-flow tests, and the
  host C platform API test. Log: `workdir/joystick-build-tests.log`.
- `python -m unittest tools.build.test_joystick_adc tools.build.test_memory_map
  tools.fpga.test_de10_lite_project`: 19 tests pass.
- `python -m unittest tools.uart_ctrl.test_uart_ctrl`: 47 tests pass.
- `python tools/build/frog_builder.py -bootstrap -tag ci`: pass.
- `python tools/build/frog_builder.py -rtl_compile -simulator`: pass, including
  source structure checks and ModelSim compilation.
- `python tools/build/frog_builder.py -dv_compile`: source-contract pass.
- `python tools/build/frog_builder.py -mmio_smoke`: pass, including sampler,
  CPU/host joystick, all write masks, and held-response checks.
- UART host, CSR, register-file, PS/2, VGA, and RV32I component smokes pass.
  The default-native level0 aggregate reaches conformance and fails its native
  software build; the seven preceding component tests pass. The explicit
  `python tools/build/frog_builder.py -rv32i_conformance -level level0
  -software_toolchain wsl` run passes all six focused CPU programs. Use
  `-software_toolchain wsl` for a complete level0 run on this Windows host.
- `python tools/build/frog_builder.py -software_image_sim -selector c-smoke
  -software_toolchain wsl`: CPU executes 52,067 checked retirements; all seven
  new joystick word/byte/API-echo oracles pass. Overall selector still fails
  its two existing final VGA character oracles (row 6 columns 1/2 read spaces
  instead of `=0`). An untouched archive of HEAD `3c5247f` under
  `workdir/joystick-baseline` reproduces the identical two failures (52,048
  retirements). Neither run is recorded as an overall passing simulation.
- Builder full compile with Quartus 25.1 and WSL software build passes.
  Fitter reports ADC=1/2 and PLL=1/4. TimeQuest reports 50/25/10 MHz clocks and
  worst setup/hold/recovery/removal/pulse-width slack of
  7.210/0.148/17.435/0.309/9.328 ns respectively. All ten initialized memory
  bindings pass. `quartus_flow.validate_fitted_base(..., 'frog-welcome')`
  independently authenticates the final source/project/database artifacts.
- Synthesis, level1 regression, and safe-program dry runs pass as planned-only
  checks. No board programming or physical analog measurement was performed.

The old ADC PLL width warning is absent. Quartus retains ordinary legacy
width/unused-signal and unrecognized `ASYNC_REG` warnings. The vendor ADC core
also reports unused `sync_ctrl_state_nxt` in its disabled dual-ADC logic.
Fitter warning 15058 concerns phase compensation on the PLL's dedicated C0 ADC
route: the design has no external ADC clock port and requires conversion
frequency, not phase alignment to a board output. TimeQuest confirms the
10 MHz frequency and positive timing. This warning is retained for review,
not suppressed; analog performance still requires the physical test above.
The existing SDC also leaves external I/O paths incompletely constrained;
positive internal timing is not full board-I/O timing closure.

## SW Extension Validation Evidence (2026-09-07)

- Baseline commit: `788cbbd5d113d4eb48fb9365c03aa5bc98e47f3c` on
  `feature/joystick-support`. The ADC wrapper, sampler and Qsys source are
  byte-for-byte unchanged. X/Y offsets, masks, read behavior and API are retained.
- `python tools/build/frog_builder.py -memory_map_generate` followed by
  `-memory_map_check`: pass. Only generator-owned constants/provenance changed.
- `python -m unittest tools.build.test_memory_map tools.fpga.test_de10_lite_project
  tools.build.test_joystick_adc`: 19 tests pass, including unique pin assignments.
- `python -m unittest discover -s tools/build -p 'test_*.py'`: 233 tests,
  successful with four environment-dependent skips. Log:
  `workdir/joystick-button-build-tests.log`. To cover the skipped native host C
  compiler path, `wsl --cd /mnt/c/git_proj/frog-bui python3 -m unittest
  tools.build.test_frog_builder.RegressionRunnerTests.test_platform_library_behaviors_execute_on_host`
  passes, including released/pressed API, reserved-bit and read-side-effect checks.
- Builder `-bootstrap -tag ci`, `-rtl_compile -simulator`, `-dv_compile`, and
  `-mmio_smoke`: pass. RTL structure is 47/47 and ModelSim compilation succeeds.
  MMIO simulation includes the exact 250000-cycle default and both-edge bounce
  tests. ModelSim ASE does not evaluate concurrent assertions; executable
  immediate checks provide the reported simulation evidence.
- `python tools/build/frog_builder.py -regression -level level0
  -software_toolchain wsl`: all 8 entries pass (UART, MMIO, CSR, register file,
  PS/2, VGA, CPU smoke, and six-program CPU conformance). Evidence:
  `workdir/regression/level0/summary.md`.
- `python tools/build/frog_builder.py -software_image_sim -selector c-smoke
  -software_toolchain wsl`: software build/compile pass; 52072 retirements match
  the reference model. All X/Y and four new button oracles pass (API echo,
  pressed/released host reads, reserved byte). The overall test still fails
  the same two pre-existing row-6 VGA text oracles documented above; those
  checks are retained and the result is not relabeled PASS. Evidence:
  `workdir/builder-logs/software_image_sim_c-smoke_latest.log`.
- `python tools/uart_ctrl/uart_ctrl.py --dry-run burst-read 0x20000058 3`:
  packet construction passes without contacting hardware.
- `python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome
  -software_toolchain wsl` with Quartus 25.1 on PATH: PASS. Every declared output
  exists and all ten RAM initialization bindings pass. Worst setup/hold/recovery/
  removal/pulse-width slack: 6.981/0.147/17.143/0.422/9.330 ns. Final fitted-source
  authentication (`quartus_flow.validate_fitted_base`) also passes.
- Fitted `.pin` confirms `JOYSTICK_SW_N`, AB7, input, 3.3-V LVTTL, weak pull-up Y.
  Synthesis reports both receiver registers preserved and their Quartus
  synchronizer-identification attributes accepted. Timing finds six synchronizer
  chains, shortest two registers. Quartus still warns that portable `ASYNC_REG`
  is unrecognized; the additional Quartus-specific attributes are applied.
  The earlier ADC compensation warning and incomplete external-I/O constraints
  remain documented; positive internal slack is not full external-I/O closure.
- Full compile evidence:
  `workdir/fpga/rv_cpu/de10_lite/frog-welcome/quartus_full_compile/reports/quartus_full_compile.json`.
  No board programming, physical measurement, commit or push was performed for
  this extension. Generated outputs remain ignored.
