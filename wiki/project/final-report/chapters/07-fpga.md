# 7 FPGA realization and deployment

## 7.1 From portable RTL to board connections

The portable CPU and platform modules describe logical behavior. The DE10-Lite top makes that behavior physical by connecting board clocks, reset, switches, keys, LEDs, seven-segment displays, UART, PS/2 and VGA. The Quartus Settings File (QSF) assigns top-level ports to package pins and electrical standards. The Synopsys Design Constraints (SDC) file states timing relationships and exceptions. Both are maintained source inputs; a schematic-looking block diagram does not replace them. [17]

The board oscillator enters on MAX10_CLK1_50/P11. UART RXD and TXD use Arduino D0/AB5 and D1/AB6; adapter transmit connects to FPGA receive and vice versa. PS/2 uses the separate GPIO header V10/W10. Joystick switch D2/AB7 is distinct from both analog A2 and GPIO[2]. VGA carries four bits each for red, green and blue plus horizontal and vertical synchronization. All used digital interfaces follow the board's defined electrical contract; the analog axes use dedicated ADC routing rather than invented digital QSF ports. [9], [10], [17]

Board inputs and outputs also have polarity. The physical keys are active-low, but the top passes `~KEY` into the typed platform record. HEX outputs use the established segment encoding and board electrical polarity. A software API should describe the observable value after these wrappers, while a wiring instruction must describe the physical pin. Keeping those two viewpoints explicit prevents a correct module-level sentence from being misapplied to the whole board.

## 7.2 Clocks, reset and physical memory timing

Figure 19 shows the actual source-derived clock structure. Despite its historical name, `frog_de10_25mhz_pll` currently wraps a portable divide-by-two circuit. Its lock-like state qualifies reset release; it is not evidence of a vendor PLL serving the CPU. A separate real PLL supplies the ADC's 10 MHz conversion clock. The CPU, platform and pixel scanner use 25 MHz. These distinctions are checked against the top, wrapper and SDC rather than inferred from module names. [17]

:::figure clocks

KEY0 asserts reset asynchronously. Release is synchronized through two flops in the destination domain, and the SoC remains reset while its clock wrapper is not ready. UART and PS/2 pins cross through receiver synchronizers; the external joystick switch has its own two-flop and debounce path. The SDC declares the 20 ns reference and the divide-by-two generated clock, derives ADC PLL clocks and applies device/model clock uncertainty. Its asynchronous-input exceptions are purposeful, but do not amount to a complete board-level timing model.

The instruction memory requires particular attention. Portable simulation can provide a combinational fetch response, whereas FPGA memory blocks have specific registered-port behavior. `frog_quartus_imem` captures the fetch address using the inverted platform clock and leaves the output unregistered. This provides the half-cycle fetch/decode interval discussed in Chapter 3. The second port supports data-side access and host loading. Replacing it with a rising-edge output register would add latency and require a corresponding control redesign. [3], [17]

IMEM and DMEM each contain 64 KiB logically. Text and Font each contain 4 KiB, making 136 KiB, or 1,114,112 bits, across the four regions. Allocated M9K capacity can exceed those logical bits because the design needs suitable widths, byte lanes and ports. The historical fit used 136 M9Ks, whose allocated block capacity is 1,253,376 bits. A shorter C program does not shrink the declared RAM capacity; it changes the initialized content. [2], [18]

Memory inference and vendor wrappers are therefore part of implementation, not merely backend syntax. DMEM supports CPU/host ports; display storage supports scanout alongside CPU-side access. Same-address collisions and shared-port arbitration retain their explicit contracts. The initialized memories bind generated MIFs to physical RAM instances. Authenticating those bindings is necessary because a successful compile with stale memory contents could still boot the wrong application.

## 7.3 Three different deployment operations

Figure 20 compares FPGA configuration, live software loading and MIF reload. A full Quartus flow synthesizes RTL, fits the circuit, analyzes timing and assembles a SRAM Object File (SOF). Programming that file through USB-Blaster configures the FPGA. UART `load-image` instead writes program/data/display memories in an already running FROG configuration. MIF reload updates initialization data within a compatible fitted design and assembles a new SOF; programming that SOF remains a separate hardware operation. [17], [21]

:::figure deployment

An updated SOF therefore does not necessarily imply a redesigned CPU. It may contain the same fitted logic and a different software initialization image. Conversely, a software selector cannot add a new RTL diagnostic to a board configuration that lacks it. This distinction influenced the PS/2 diagnostic: an additive status bit belonged in the maintained hardware path rather than in an imagined software-only selector that could alter the circuit. [20]

The builder owns synthesis, full compile, reload and safe programming. Safe programming binds the selected artifact to a successful report, checks hashes and requires an unambiguous programmer target. Reload authenticates its fitted base and memory bindings instead of accepting an arbitrary old SOF. These checks prevent common stale-artifact mistakes. They still do not establish that a keyboard worked or that a monitor accepted the output after programming.

:::table flows | Verified command forms and their effects. Hardware-changing examples are documented, not executed for this report.
Command form | Effect / evidence state
python tools/build/frog_builder.py -software_image -selector hello-name -software_toolchain wsl | Builds target software images on the host
python tools/build/frog_builder.py -quartus_full_compile -selector basic-computer -dry_run | Resolves a compile plan; no Quartus execution
python tools/build/frog_builder.py -quartus_full_compile -selector basic-computer -software_toolchain wsl | Builds a fitted FPGA image when the required tools are available
python tools/build/frog_builder.py -mif_reload -selector snake-game -base_selector frog-welcome -dry_run | Plans compatible initialization reload only
python tools/build/frog_builder.py -safe_program -selector basic-computer | Programs an authenticated current artifact; changes hardware state
python tools/uart_ctrl/uart_ctrl.py --port COM4 load-image --image-manifest workdir/build/software_images/hello-name/hello-name.image.json | Loads software into existing hardware; changes live memories

## 7.4 Timing evidence and its limits

The original basic-computer fitter report dated September 7, 2026, 19:15:33 was available in the primary checkout's ignored output and matched the SHA-256 retained in overview provenance. It reports successful fitting with Quartus Prime 25.1std.0 Lite for 10M50DAF484C7G. Its report does not embed a Git SHA. The maintained audit attributes its inputs to 33ea8f1 by comparison of 49 staged files: 48 matched after newline normalization, while QSF differed by explained builder settings and MIF lines. That is a source-match inference, not an original report field. [1], [18]

TimeQuest reports positive checked setup, hold, recovery, removal and minimum-pulse-width results, with recorded worst slacks of 6.981, 0.147, 17.143, 0.422 and 9.330 ns respectively. External I/O paths were not fully constrained. Consequently the report supports successful fitting and the stated checked timing results, not complete timing closure for every board interface. The presenter-reported difficulty at 50 MHz is retained as human context; no retained 50 MHz report was found to establish a quantitative comparison.

No FPGA programming, RAM write, image replacement or new compile was performed to author this report. The selected report source snapshot is later than this historical fit and includes the PS/2 activity diagnostic. Resource counts and timing values are therefore presented as dated implementation evidence, not as measurements freshly produced from snapshot S. This separation is essential when a document spans both evolving source and retained hardware records.
