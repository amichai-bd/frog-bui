# FPGA Commands: Start Here

Use this page to choose and run a DE10-Lite FPGA command. You do not need to
build a command from placeholders: copy the complete command for your task.

Run every command from the repository root. The examples use `frog-welcome`,
the default standalone board demo. The older `fpga-demo`
question-and-answer image remains available as a separate selector.

The examples below use the RISC-V compiler in WSL. If
`riscv64-unknown-elf-gcc` is already available natively, remove
`-software_toolchain wsl`. Quartus still runs natively on Windows.

## Math Game: Beginner Copy/Paste Guide

This is the shortest Windows PowerShell workflow for the interactive
`fpga-demo` math game. These examples use this repository checkout and the
connected USB-UART on `COM5`.

### One-time preparation

```powershell
cd C:\git_proj\frog-bui
python -m pip install -r tools\uart_ctrl\requirements.txt
$env:PATH = "C:\altera_lite\25.1std\quartus\bin64;$env:PATH"
```

- `cd` selects the repository checkout containing the game.
- `pip install` installs the serial-port library used by the UART tool.
- the `PATH` line lets the builder find Quartus in this PowerShell window.

### Build and put the game on the board

For a first build, or after changing RTL, run:

```powershell
python tools\build\frog_builder.py -quartus_full_compile -selector fpga-demo -software_toolchain wsl
python tools\build\frog_builder.py -safe_program -selector fpga-demo
```

The first command builds the RISC-V game and FPGA design and creates a SOF. It
does not change the physical board. The second command authenticates that SOF
and programs it through USB-Blaster; this is the command that changes the
board.

After changing only C software, the faster equivalent is:

```powershell
python tools\build\frog_builder.py -mif_reload -selector fpga-demo -software_toolchain wsl
python tools\build\frog_builder.py -safe_program -selector fpga-demo -artifact_flow reload
```

MIF reload reuses the compatible fitted FPGA design, replaces its initialized
software/display memories, and assembles a new SOF. Safe-program then puts that
new SOF on the board.

### Play the game

1. Start the packetized interactive-input frontend:

   ```powershell
   python tools\uart_ctrl\uart_ctrl.py --port COM5 interactive-input
   ```

2. Type `yes` and press Enter normally. Each character is one acknowledged
   `APPLICATION_INPUT` packet; Enter sends `0x0d` and Backspace sends `0x08`.
3. The VGA status line remains `PACKET UART READY` with any SW9 value. The
   current line remains visible while the CPU waits for Enter.
4. For the first question, type `5` and press Enter to produce
   `WRONG, TRY AGAIN.` and `4` produces `CORRECT! LED PARTY!`.
5. Watch LEDR0 through LEDR9 chase after a correct answer. The next question
   accepts a whole line, so `56` is one answer rather than two answers.
6. Type `q` at an answer prompt to return to the start menu. Type `no` at the
   start menu to stay out of the game, or send `yes` to play again.
7. Press Ctrl+C to close the host frontend. Ctrl+C is not sent to the CPU.

The running FROG CPU reads the bytes from application-input MMIO; the host does
not halt the CPU or write an answer flag. The finite `application-input` command
remains available for scripts. If it batches a complete line and carriage
return into one packet, intermediate VGA input text may be rendered and cleared
between display scans; that is expected rather than a missing FIFO/VGA write.

### Return to debug commands

After ending `interactive-input` with Ctrl+C, run packet debug commands on the
same port; no UART mode switch is required:

```powershell
python tools\uart_ctrl\uart_ctrl.py --port COM5 ping
python tools\uart_ctrl\uart_ctrl.py --port COM5 halt
python tools\uart_ctrl\uart_ctrl.py --port COM5 read 0x20000018
python tools\uart_ctrl\uart_ctrl.py --port COM5 resume
```

SW9 is an ordinary CPU-visible input and does not select UART behavior.

## Which Command Do I Run?

| I want to... | Copy and run this | What it creates or changes | Physical FPGA changes now? | What next? |
| :--- | :--- | :--- | :---: | :--- |
| Build the default welcome FPGA image after changing RTL | `python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome -software_toolchain wsl` | Software/MIF files, reports, and a new SOF | **NO** | Run the program command below. |
| Program the SOF onto the board | `python tools/build/frog_builder.py -safe_program -selector frog-welcome` | Programs an existing SOF; creates no new SOF | **YES**, over JTAG | Look at VGA and try the board controls. |
| Put changed software into a new SOF without a full compile | `python tools/build/frog_builder.py -mif_reload -selector frog-welcome -software_toolchain wsl` | Software/MIF files and a new SOF | **NO** | Run `-safe_program` with `-artifact_flow reload`. |
| Build only the software and memory files | `python tools/build/frog_builder.py -software_image -selector frog-welcome -software_toolchain wsl` | Software/MIF files and an image manifest; no SOF | **NO** | Use MIF reload or UART loading. |
| Load software into an already-running FPGA over UART | Run the two commands in [UART software loading](#uart-software-loading). | Changes running CPU memory; no SOF | **YES**, software only | Use the new program immediately. |
| Check whether RTL synthesizes | `python tools/build/frog_builder.py -quartus_synth -selector frog-welcome -software_toolchain wsl` | Software/MIF files and a synthesis report; no SOF | **NO** | Run full compile when you need a SOF. |

A **SOF** is the file Quartus programs into the FPGA. Creating a SOF does not
change the board. Only `-safe_program` changes the FPGA configuration.

## Most Common Workflow: Build And Program

Run these two commands in order:

```powershell
# 1. Build software and create a new SOF. The board is not changed yet.
python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome -software_toolchain wsl

# 2. Program that SOF onto the physical board over USB-Blaster JTAG.
python tools/build/frog_builder.py -safe_program -selector frog-welcome
```

```text
source + frog-welcome -> full compile -> new SOF -> program -> FPGA changes
```

After programming `frog-welcome`:

| Board part | What it does |
| :--- | :--- |
| `SW[2:0]` | Chooses one of eight demo modes. |
| `KEY1` | Advances to the next word; release it before pressing again. |
| `HEX0..5` | Shows the selected word or value. |
| `VGA` | Shows the current mode, index, word, and HEX value. |
| `LEDR` | Shows output for the selected mode. |

The welcome demo runs by itself. It does not need the UART tool or another
program running on the PC.

## I Changed Only Software

Choose one of these two workflows.

### Create A New SOF

Use this when you want the software saved in a new SOF and a compatible full
compile already exists for `frog-welcome`.

```powershell
# 1. Create a new SOF with the changed software. The board is not changed yet.
python tools/build/frog_builder.py -mif_reload -selector frog-welcome -software_toolchain wsl

# 2. Program the new reload SOF. The physical FPGA changes now.
python tools/build/frog_builder.py -safe_program -selector frog-welcome -artifact_flow reload
```

If reload reports that its base is missing or incompatible, run the full
compile workflow instead.

### UART Software Loading

Use this for the fastest software-only update when a compatible FROG design is
already running. Replace `COM4` with your USB-UART port.

```powershell
# 1. Build the software image. No SOF is created and the board is not changed.
python tools/build/frog_builder.py -software_image -selector frog-welcome -software_toolchain wsl

# 2. Load it into the running FPGA. CPU memory and execution change now.
python tools/uart_ctrl/uart_ctrl.py --port COM4 load-image --image-manifest workdir/build/software_images/frog-welcome/frog-welcome.image.json
```

UART loading does **not** create a SOF, run Quartus, or change the FPGA logic.

```text
software image -> USB-UART -> running CPU memory changes
```

### Try The Hello-Name Program

With the current 25 MHz FROG design programmed and its USB-UART visible as
`COM3`, build and load the minimal public-API example:

```powershell
python tools/build/frog_builder.py -software_image -selector hello-name -software_toolchain wsl
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto load-image --image-manifest workdir/build/software_images/hello-name/hello-name.image.json
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key left-shift --action press
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key a --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key left-shift --action release
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key d --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key a --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto input-key enter --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto halt
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto burst-read 0x20001000 16
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto burst-read 0x20001040 16
python tools/uart_ctrl/uart_ctrl.py --port COM3 --transport auto resume
```

The first VGA row must begin `What is your name? Ada`; the second must begin
`Hello Ada!`. UART carries PS/2 Set-2 key events here, so the application uses
the same `frog_scanf` path as a physical keyboard. Use selector
`hello-name-explicit` to run the no-include teaching version instead.

## What Do The Flags Mean?

### Builder actions

Choose exactly one action per builder command.

| Flag | What it does | Creates a SOF? | Changes the board? |
| :--- | :--- | :---: | :---: |
| `-quartus_full_compile` | Builds the selected software and performs a complete FPGA compile. | **YES** | **NO** |
| `-safe_program` | Programs an existing builder-created SOF over USB-Blaster JTAG. It does not compile. | **NO** | **YES** |
| `-mif_reload` | Rebuilds software and creates a new SOF from a compatible full-compile result. | **YES** | **NO** |
| `-software_image` | Builds software, MIF files, and an image manifest without running Quartus. | **NO** | **NO** |
| `-quartus_synth` | Runs analysis and synthesis without creating a final SOF. | **NO** | **NO** |

### Builder options

Options go after the action, in any order.

| Flag | Meaning |
| :--- | :--- |
| `-selector frog-welcome` | Selects the software stored in or associated with the FPGA image. `frog-welcome` is the default board demo. |
| `-software_toolchain wsl` | Runs only the RISC-V software compiler in WSL. Remove it when the compiler is available natively. Do not use it with `-safe_program`; programming does not compile software. |
| `-artifact_flow <flow>` | Limits `-safe_program` to a `full` or `reload` SOF. Default `auto` selects the declared current result. |
| `-cable <name-or-index>` | Selects a USB-Blaster when more than one is connected. |
| `-quartus_pgm <path-or-name>` | Overrides the Quartus Programmer executable. Most users do not need it. |
| `-dry_run` | Validates and prints the plan without compiling or touching hardware. |
| `-json` | Prints machine-readable output. |

The older `-test frog-welcome` spelling remains a supported alias for
`-selector frog-welcome`. New FPGA commands should use `-selector`.

### UART options

UART options must appear before `load-image`.

| Flag | Meaning |
| :--- | :--- |
| `--port COM4` | Selects the USB-UART serial port. Replace `COM4` with your port. |
| `--image-manifest <path>` | Selects the builder-generated software image to load. |
| `--baud <rate>` | Changes the UART rate from the default `1000000`. |
| `--transport auto\|d2xx\|serial` | Auto prefers low-latency D2XX on Windows and falls back to pyserial. |
| `--timeout <seconds>` | Changes the default `1.0` second response timeout. |
| `--dry-run` | Prints the UART packets without opening a serial port. |
| `--json` | Prints machine-readable output. |

## Check A Command Without Running It

Add `-dry_run` to a builder command:

```powershell
python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome -software_toolchain wsl -dry_run
python tools/build/frog_builder.py -safe_program -selector frog-welcome -dry_run
```

Dry-run **does not** prove that Quartus, JTAG, UART, or the physical board
works. It only validates the command plan.

## Help And Common Problems

```powershell
python tools/build/frog_builder.py --help
python tools/uart_ctrl/uart_ctrl.py load-image --help
```

| Problem | What to do |
| :--- | :--- |
| I changed RTL, but `-safe_program` did not rebuild it. | Run `-quartus_full_compile` first. Programming never compiles. |
| Reload says its base is missing or incompatible. | Select a current compatible full-compile base explicitly, or create one with Full Compile. |
| More than one USB-Blaster was found. | Add `-cable <name-or-index>` to `-safe_program`. |
| UART cannot open `COM4`. | Replace `COM4` with the port shown by Windows Device Manager. |
| A Quartus command is not found. | Run on a machine with Quartus installed and available on `PATH`. |

For implementation contracts and artifact details, see the
[FPGA BKM](BKM-fpga.md), [Quartus flow specifications](quartus/README.md),
the [safe-programming specification](de10_lite/programming.md), the [friendly wrapper reference](../../tools/frog-build/specs.md), and the [UART CLI reference](../../tools/uart-cli/specs.md).
