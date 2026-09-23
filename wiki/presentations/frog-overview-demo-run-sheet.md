# FROG Overview Demo Run-Sheet

Prepare three tabs for the 30-slide overview: the presentation, the published
Wiki/Execution Atlas, and the actual FPGA Control Center. This is an operator
plan, not evidence of a new hardware run. This editorial revision does not
connect to, program, load or write the board. The planned main talk is **44:15**;
optional source exploration is outside that budget.

## Prepare Before the Talk

1. Open the [presentation](frog-system-overview.html), the
   [published Execution Atlas](https://amichai-bd.github.io/frog-bui/execution-atlas.html),
   and the actual GUI. On Windows, double-click the repository's `run_gui.cmd`.
   It delegates to `cfg/bin/frog-uart-gui.cmd`; leave the server window running.
   The default GUI URL is `http://127.0.0.1:8765`.
2. Identify the board's actual serial endpoint from the GUI port selector and
   operating-system device information. Do not assume COM4 or COM5. Connect only
   as an explicitly authorized operator. Keep CLI and GUI from opening the same
   endpoint simultaneously.
3. Confirm that the board already contains the compatible FROG hardware. If it
   does not, prepare that separately using the documented
   [programming flow](../src/fpga/de10_lite/programming.md). A SOF is programmed
   through JTAG/USB-Blaster; it is not sent through UART. Do not add a long FPGA
   compile to the talk.
4. Prepare the BASIC computer image before the audience arrives. The exact
   Windows/WSL build command below is derived from the selector manifest. It
   creates files; it does not load the board. A configured native RISC-V toolchain
   can use the same command without `-software_toolchain wsl`.

```text
python tools/build/frog_builder.py -software_image -selector basic-computer -software_toolchain wsl
```

5. Only with separate operator authorization to replace current program/data
   RAM, disconnect the GUI and use the following PowerShell commands. Enter the
   actual confirmed serial endpoint when prompted. Image loading clears the
   previous program and BASIC session files; preserve any needed work first.
   The loader halts, acknowledges the writes, resets PC, then resumes. Stop on
   any error; do not improvise writes or repeat partial operations blindly.

```powershell
$FrogPort = Read-Host 'Confirmed FROG serial endpoint'
python tools/uart_ctrl/uart_ctrl.py --port $FrogPort load-image --manifest workdir/build/software_images/basic-computer/basic-computer.image.json
```

6. Reconnect the GUI after the CLI releases the endpoint. Confirm the BASIC
   editor is already visible and responsive. Check `FILES`, save any dirty
   editor, and reserve one free RAM file slot and the unused name `TALK`.
   If the directory is full or the name is in use, use the recorded fallback;
   this plan does not delete existing files. Rehearse the exact physical-keyboard
   sequence below before the talk. No such board rehearsal was performed by this
   presentation-editing task.
7. Keep the five unchanged recordings available through the deck, including
   local-file playback if network access fails. Their historical Ada text stays
   unchanged. The GUI screenshot is dated 18 September 2026 and is disconnected,
   with CPU state unknown. It is a truthful UI fallback, not a connected session.

## Slide 19 — BASIC, 3:50 Total

Use about 70 seconds for C versus interpreter, then about 150 seconds for the
edit/save/open/run sequence. The CPU executes RISC-V in both cases. The host
may supply key events, but the BASIC editor and interpreter run on FROG.

Type each line into the already running BASIC computer and press Enter:

```text
NEW TALK
10 PRINT "HELLO ADI"
20 END
SAVE
RUN
```

Expected observations: `NEW BUFFER`, stored numbered lines, `FILE SAVED TO RAM`,
then `HELLO ADI` and `PROGRAM ENDED`. These are expected labels verified from
source, not newly observed board output. Then type `EDIT 10` and press Enter.
The existing line is recalled into the input prompt. Use Backspace until that
recalled command is empty, type the replacement below, then continue:

```text
10 PRINT "HELLO FROG"
SAVE
OPEN TALK
RUN
```

Expected: the same saved file is updated, `FILE OPENED` appears, and execution
prints `HELLO FROG`. Escape stops a running program and returns to the editor.
Return to presentation slide `#c-basic`. Do not call this persistence: SAVE is
a RAM copy and files disappear on reset, power loss or program reload. This is
a simple supported language demonstration, not a modification of game rules.

**Recorded fallback:** open the slide's original BASIC session replay. Use its
Create/Write/Save/Open/Run/Edit chapters and seek past prolonged typing as needed.
The recording types `TOUR` and `HELLO FROM FROG`, not the proposed TALK example.
Say “recorded board session”; do not claim the source was just changed live.
Do not rerun the broad board-acceptance script merely to fill demo time: its
default flow reloads the image and changes multiple RAM files.

## Slide 24 — Actual GUI, 3:50 Total

Switch to the prepared GUI tab after briefly explaining the shared backend.

1. Point out the selected endpoint. If disconnected, choose the confirmed port
   and click **Connect & Ping**. Acknowledgement establishes the UART endpoint;
   ping does not prove CPU run/halt state.
2. Open **Board**. Use its refresh control to inspect **Board I/O**, then click
   **Capture VGA Snapshot**. Describe this as a reconstruction from Text and Font
   RAM, not a VGA photograph. Capture does not automatically halt the CPU; while
   running, the display may change during the read. This operation is much slower
   than the approximately 59.52 Hz physical scanout.
3. With operator authorization, and a prepared program that does not itself
   change LEDR, record the current LEDR state. Click **LEDR0** once, observe the
   acknowledged change and the physical LED if visible, then click it again to
   restore the recorded value. Distinguish an acknowledged write from a physical
   observation. If the state changes unexpectedly or any command fails, stop
   the demonstration and report that outcome.
4. Return to presentation `#control-tools`. Do not enter image loading, FPGA
   programming, calibration or a long compile during this segment.

**Disconnected fallback:** keep the actual GUI open without connecting. Show its
port selector, Board/Memory pages and disabled controls; explain the intended
operation without clicking a board action. Alternatively enlarge the maintained
disconnected capture in the deck and identify its date. The historical
greeting/marker recording can show an authentic past exchange; it does not
establish that today's board is connected.

The slide's CLI commands are explicitly plan-only and safe to reproduce without
a serial endpoint:

```text
python tools/uart_ctrl/uart_ctrl.py --dry-run ping
python tools/uart_ctrl/uart_ctrl.py --dry-run read 0x10000000
```

For a separately authorized live CLI check, disconnect the GUI first and use
the selected endpoint, not an example port. These commands inspect a DMEM word;
they do not demonstrate all address permissions or read a consuming input FIFO.

```powershell
$FrogPort = Read-Host 'Confirmed FROG serial endpoint'
python tools/uart_ctrl/uart_ctrl.py --port $FrogPort ping
python tools/uart_ctrl/uart_ctrl.py --port $FrogPort read 0x10000000
```

## Slide 27 — Wiki / Atlas, 2:00 Total

Use about 60 seconds for documentation correspondence and publication, then
switch to the prepared [Execution Atlas](https://amichai-bd.github.io/frog-bui/execution-atlas.html).
Expand one CPU or DV role group, open a real source item such as
`src/dv/rv_cpu/tb/rv_cpu_tb_pkg.sv`, and follow the corresponding documentation
link. Return to `#wiki`. The Atlas is a curated view; source and documentation
are not duplicate file trees. AI assists authoring; the generator validates and
builds pages; Pages publishes main pushes or manual dispatch.

**Local fallback:** generate a local site in preparation. The Atlas uses browser
libraries from public CDNs; these must be reachable or already cached. A local
server alone does not guarantee offline Atlas operation:

```text
python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site
python -m http.server 8786 --bind 127.0.0.1 --directory workdir/wiki_site
```

Open `http://127.0.0.1:8786/execution-atlas.html`. If neither site is available,
use the source/deployment preview on slide 27 and say that publication navigation
is unavailable. Do not present a broken link as a successful demo.

## Evidence, Time and Exit

The complete route budgets 44:15, including these selected interactions. Slides
3–5 have 40, 45 and 35 seconds respectively. Most source popups are for questions;
opening every one will overrun the plan. Keep the greeting and PS/2 diagnostic
optional rather than adding another closing walkthrough.

Restore any changed LED value, leave the board in the operator's agreed state,
and disconnect the GUI when finished. Stop a local HTTP server with Ctrl+C.
Closing the GUI launcher window stops its server; after Ctrl+C in a batch
window, answer `Y` if asked to terminate the batch job. Do not delete a worktree
while the presentation is still being served from it.

Source references: [BASIC computer contract](../src/sw/platform-stack/basic-computer.md),
[UART CLI](../tools/uart-cli/specs.md), [UART GUI](../tools/uart-gui/specs.md),
[FPGA programming](../src/fpga/de10_lite/programming.md), and the source previews
embedded in the presentation. Current technical audit: 23 September 2026,
revision `4261cd4`; historical recording/measurement revisions remain in
[the provenance record](https://github.com/amichai-bd/frog-bui/blob/main/wiki/presentations/assets/frog-overview-provenance.json).
