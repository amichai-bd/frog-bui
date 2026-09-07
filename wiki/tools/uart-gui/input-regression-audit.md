# GUI keyboard and joystick acceptance audit

Exploratory branch: `feature/joystick-support`. The work is now tracked by
[issue #267](https://github.com/amichai-bd/frog-bui/issues/267); see the
[workflow and final validation record](../../src/fpga/de10_lite/joystick-validation.md). Local checkpoint of the previously working
joystick/software-input changes: `2d9ba40` (no generated outputs).
Comparison base: local `origin/main`, `3c5247f`. No reset/restore of local work.

## Root-cause evidence

The Games frontend and Set-2 decoder matched origin/main before this fix.
The shipped frontend accepted only English alphanumeric `KeyboardEvent.key`
values and silently dropped layout-dependent characters before UART. A real
English R event was acknowledged and returned the existing FPGA Tetris image
to its start screen even before the fix. The new handler regression failed on
Hebrew `key=U+05E9 (shin), code=KeyA` before the fix; Enter/Space/digits were accepted.
The user's exact OS layout at the time of the original failure was not captured,
so that historical attribution cannot be proven from the later readback alone.

The shared fix retains ASCII key text/case and falls back to physical KeyA-Z
positions for non-English layout characters. This is an English Set-2 keyboard
interface, not Unicode text entry. Click now reactivates an already-focused
controller after an intervening disabled state; blur and browser form fields
remain separate. No transport protocol, RTL, MMIO, ADC thresholds, or Snake
rules were changed in this fix.

## Application audit

| GUI application | Target | Input path / acceptance |
| --- | --- | --- |
| Math Challenge | fpga-demo | Games letters/digits/Enter/Backspace. Live Y starts, edited 4 scores, Q acknowledged. |
| FROG Snake | snake-game | Games WASD/P/R/Q/Enter; independent joystick API. Live W produces an upward-facing head, P pauses; R/Enter/Q acknowledged. Shared handler and host arbitration/reversal tests also pass. |
| FROG Runner | dino-game | Games Enter/Space/W/P/R/Q. Live input and stopped-screen readback. |
| Tic-Tac-Toe | tic-tac-toe | Games text + digits; live Keren (Backspace editing), Ada, rounds and moves; joystick cursor/button and corrected single-step behavior subsequently accepted by the human. |
| FROG Tetris | tetris-game | Games Enter/A/D/W/held-S/Space/P/R/Q. Live movement/drop/pause/restart/quit and FPGA readback. |
| Programs using shared text | hello-name, console-demo, basic-computer, basic-stress, snake-basic, snake-native | Separate submitted Application Input text route; does not use Games key-value whitelist. Existing Set-2 mapping and form behavior retained. Experimental program gameplay not modified. |
| Finite validation | c-smoke | Automated platform input/stdio tests, not a Games controller. |

Tic-Tac-Toe alone gains application-specific behavior: center-cell cursor,
one step per excursion (100 ms of stable CENTER rearms it), clamped edges,
click on open cell, digits over
a simultaneous click. Each occupied cell renders one X/O; bracket highlighting
and names/scores/board layout remain. Setup/round transitions still use Enter.

## Automated evidence

- `node tools/uart_ctrl/test_gui_keyboard.cjs`: PASS; actual frontend handlers,
  every manifest-advertised game key, A-Z/a-z, digits, special keys, non-English
  physical-letter fallback, focus/click/blur, shortcuts, composition and S release.
- `python -m unittest tools.uart_ctrl.test_uart_ctrl tools.uart_ctrl.test_uart_gui
  tools.build.test_frog_builder`: 183 PASS, with Node on PATH.
- WSL host platform-library and software-demo tests: 2 PASS; includes shared
  joystick behavior, Snake arbitration/reversal, Tic-Tac-Toe Set-2/stdio names,
  Backspace, digit moves, cursor latch, occupied rejection and exact mark counts.
- `-memory_map_check`: PASS. Tic-Tac-Toe and game image builds: PASS.
- `-software_image_sim -selector uart-application-input -software_toolchain wsl`:
  PASS, 3059 reference checks, 14 input checks, zero errors.
- `hello-name` SoC simulation: FAIL, 54 VGA oracle mismatches. The untouched
  origin/main worktree reproduces the same 54 failures and retire counts. This
  is existing DV evidence, not a green input validation result.
- Tetris SoC simulation: BLOCKED by ModelSim license process/RPC EOF, including
  a second standalone run. Its host and live FPGA evidence do not replace that
  missing simulation pass.

A live normal-form editing check left the transmitted-character count unchanged.
The final GUI session is connected to COM5 with the updated Tic-Tac-Toe loaded
and the laptop controller active. Subsequent human physical acceptance is recorded
in the issue's validation record, including the corrected single-step cursor.

Generated logs and live GUI/VGA snapshots are retained under ignored
`workdir/input-*`. Full Quartus compile/programming is unnecessary: the FPGA
joystick image is unchanged; Games uses fresh software builds and acknowledged
UART loading with Resume/Ping verification. These tests preceded the retrospective
issue; publication now follows the issue-correlated branch/PR workflow.

## Physical checklist

Use the current GUI Games page on COM5; click the labeled keyboard controller
and keep focus there. On the physical VGA monitor:

1. Tic-Tac-Toe: Enter; type Keren (try Backspace); Enter; type the second name;
   Enter; choose rounds 1-9 and Enter. Tilt/recenter to move brackets; rest at center for at least 100 ms. Hold tilt
   to verify no repeat. Click an open cell; keep holding to verify one mark only.
   Alternate click and digits 1-9, including an occupied cell. Each mark is one X/O.
2. Snake: Play; Enter or click; center the stick and try WASD, then tilt steering.
   P/click pause/resume; R restart; Q quit. Immediate reversal remains blocked.
3. Tetris: Play; Enter; A/D move, W rotates, hold S soft-drops, Space hard-drops,
   P toggles pause, R restarts and Q quits.
4. Runner: Enter, W/Space jump, P pause, R restart, Q quit. Math: Y/Enter,
   edited numeric answer, Q/Enter.
5. Repeat letter controls with English and Hebrew layouts. Click outside the
   controller into a normal GUI field: text should edit there without game input.
