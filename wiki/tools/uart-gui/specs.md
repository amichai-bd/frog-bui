# Tool Specification: FROG FPGA Control Center

`frog-uart-gui` launches a local Python HTTP server and a dependency-free web UI.
The implementation lives with the UART backend because it reuses that backend's
interactive connection and terminal objects:

| Path | Contract |
| --- | --- |
| `tools/uart_ctrl/uart_ctrl.py` | Shared command planner, image validation, transport, terminal adapter, packet execution, and response errors. |
| `tools/uart_ctrl/gui_controller.py` | Single-board state, operation exclusion, polling, progress, builder routing, terminal session, and diagnostics. |
| `tools/uart_ctrl/uart_gui.py` | Local HTTP server, fixed API routing, input conversion, local-origin checks, and asset serving. |
| `tools/uart_ctrl/gui/{index.html,app.css,app.js}` | Responsive views and presentation; no remote dependencies or low-level backend behavior. |
| `tools/uart_ctrl/test_uart_gui.py` | Hosted fake-transport/controller/API/asset coverage. |
| `cfg/bin/frog-uart-gui{,.cmd}` | POSIX and Windows launch wrappers. |

## Launch Contract

From the repository root:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
cfg\bin\frog-uart-gui.cmd
```

The direct form is equivalent:

```text
python tools/uart_ctrl/uart_gui.py --host 127.0.0.1 --http-port 8765
```

Git Bash uses `./cfg/bin/frog-uart-gui`; PowerShell/CMD uses
`cfg\bin\frog-uart-gui.cmd`. Shell-specific environment syntax is not
interchangeable. The POSIX wrapper chooses `python3`, then `python`, unless
`FROG_PYTHON` is set.

| Flag | Default | Behavior |
| --- | --- | --- |
| `--host <host>` | `127.0.0.1` | HTTP bind host. A non-loopback value also requires `--allow-remote`. |
| `--http-port <1..65535>` | `8765` | Local HTTP port. |
| `--no-browser` | off | Serve without opening the system browser. |
| `--allow-remote` | off | Explicitly permits a non-loopback bind; intended only for trusted networks. |

The server sends a same-origin Content Security Policy, disallows framing, has
no CORS opt-in, rejects mismatched `Origin`, limits JSON bodies to 1 MiB, and
serves only three fixed checked-in assets.

## Shared UART Backend Contract

`execute_plan_on_transport()` is the reusable interactive hook. It executes the
same validated `PlannedExchange` list as the CLI on an already-open transport.
Before/response/completed progress callbacks are observational only. CRC,
sequence, echo, target status, timeout, and response-count checks stay in the
CLI/protocol modules. Exceptions stop immediately; the callback cannot request
a retry.

The CLI still calls `execute_plan()`, which opens its normal context-managed
transport and delegates to the shared interactive hook. `SerialTransport` and
`SerialTerminal` expose explicit `close()` methods for retained sessions while
preserving their context-manager behavior.

## State And Operation Model

`GET /api/state` returns `frog.uart_gui.state.v1`. The important fields are:

| Field | Meaning |
| --- | --- |
| `connection` | `disconnected`, `connecting`, `connected`, `terminal`, or `error`; selected port/config, ping implementation ID, and last error. |
| `cpu` | Last acknowledged `running`, `halted`, or `unknown` state plus its evidence basis. Ping does not imply CPU state. |
| `operation` / `busy` | At most one UART, builder, programming, or connection operation is active. |
| `board` / `vga` | Last acknowledged canonical-MMIO snapshot and last manual 80x30 VGA read. |
| `live_update` | Explicit enable, 1..30 second interval, and board-MMIO-only scope. |
| `programs` | Selectors from `frog_builder.SOFTWARE_IMAGE_SELECTORS` and generated-manifest readiness. |
| `games` | Curated registered game selectors, controls, signatures, and play notes. |
| `game_workflow` | Compatible-base readiness, active game selector, next Play cost, MIF declaration, SW9=0 deployment, and SW9=1 optional application-UART input. |
| `host` | Platform, recommended software toolchain, WSL availability, and discovered Quartus capability/path. |
| `memory_map` | Canonical SHA, known addresses, and VGA geometry from `tools.build.memory_map`. |
| `terminal` | Raw-mode active flag, bounded display buffer, byte counts, and last error. |
| `recent_operations` / `logs` | Bounded structured history used by the UI and Copy Diagnostics. |
| `safety` | No-retry, #164, and polling declarations. |

Operations run on background threads so HTTP/UI polling remains responsive.
Starting a second operation returns `busy`. Every completed record is `passed`
or `failed`; a failure includes stable kind/message/remediation,
`automatic_retry: false`, and current phase/region/word/address where known.
Transport or protocol framing/CRC/sequence failures close the debug session and
require explicit reconnect because remaining buffered state is uncertain.

## UART And Board Actions

| UI action | Shared backend behavior |
| --- | --- |
| Connect & Ping | Open `SerialTransport`; execute the standard `ping` plan; retain only after validation passes. |
| Ping | Execute the standard `ping` plan on the retained transport. |
| Halt / Reset PC / Resume | Standard plans; update CPU state only after an acknowledged response. |
| Read / Write | Standard CLI parser, alignment/byte-enable validation, plan, and response checks; rejected locally unless halt is acknowledged. |
| Refresh Board | Explicit auto-halt, one 11-word burst read from canonical `HEX0` through `VGA_STATUS`, then resume when the GUI paused the CPU. |
| HEX/LEDR control | Explicit auto-halt, one standard canonical masked write, then resume; HEX also has a novice digit/value control. |
| Capture VGA Snapshot | Explicit HALT followed by the board snapshot and bounded burst reads covering 600 text words plus 1024 font words. Any CPU the GUI halted is resumed after success or failure, including an unknown prior state. |

HEX visualization treats the raw eight board outputs as active-low, matching
the DE10-Lite board contract. VGA color treats `[7:4]` as foreground IRGB and
`[3:0]` as background IRGB. The browser rasterizes the returned codepoints with
the captured 256-by-16 live font RAM, bit 0 leftmost, into a 640x480 canvas.
`GET /api/vga/font` exposes the immutable checked-in startup font plus its
SHA-256 for disconnected fallback and provenance. Snapshot
failures stop immediately and retain the exact phase/address; no read is retried.
SW and KEY are labeled as read-only physical inputs. Foreground/background
selectors write the VGA color register through the existing acknowledged board
write; running software may later replace that application-owned value. The
snapshot UI identifies its 1,624-word
Issue #164 exposure and directs game acceptance to the physical monitor.

Live Update defaults to 2 seconds and accepts 1..30 seconds. It reads only the
compact board-MMIO block, never VGA. It requires an acknowledged halt, never
halts implicitly, skips while another operation is active, and has an explicit
Start/Stop control. The first failed poll of any kind disables Live Update;
the failed operation and remediation remain visible and are not retried.

## Program And FPGA Actions

The GUI accepts only a selector registered by
`frog_builder.SOFTWARE_IMAGE_SELECTORS`:

| Action | Direct backend | Effect |
| --- | --- | --- |
| Build Software | `run_software_image()` | Create validated software-memory artifacts; no SOF and no board change. |
| UART Load | CLI `load-image` plan using the selector's generated `.image.json` | Halt, acknowledged writes, reset PC, resume; changes running CPU-visible memory only. |
| Full FPGA Compile | `run_quartus_full_compile()` | Complete Quartus flow and new validated SOF; no board programming. |
| MIF Reload | `run_mif_reload(base_selector=...)` | Explicit compatible fitted-base memory update and refreshed target-selector SOF; no board programming. |
| Program FPGA | `run_safe_program(artifact_flow="auto")` | Authenticate and program only the builder-owned selector artifact. No arbitrary SOF path exists in the GUI. |

The GUI never invokes vendor tools directly. Full Compile, Reload, and Program
remain self-hosted/licensed/hardware flows. Their normal report and artifact
rules remain owned by the FPGA builder specifications. On Windows, `auto`
selects the supported WSL software toolchain when `wsl.exe` is available; other
hosts select native. Quartus is discovered from the current `PATH`,
`FROG_QUARTUS_BIN`, `QUARTUS_ROOTDIR`, or standard Windows Lite install roots.
The GUI only extends its own process environment and still calls builder-owned
flows. MIF Reload is enabled when the explicitly selected fitted base has a
successful selector-bound full-compile report. It intentionally does not compare
that report's timestamp with software sources because software changes are the
purpose of reload; the builder re-authenticates all structural inputs, database,
reports, and hashes before Quartus runs. Program remains disabled until a
normalized target artifact report exists, and safe programming revalidates it.

## Registered Software Games

The Games view maps its four Play buttons directly to `fpga-demo`, `snake-game`,
`dino-game`, and `tic-tac-toe`. While #164 is open, Play requires one current
compatible fitted base, normally `frog-welcome`, then executes one builder-owned
MIF Reload for the selected software image, reload-only safe programming, and a
debug reconnect/ping followed by one explicitly acknowledged Resume. Ping alone
does not establish CPU state. MIF Reload itself builds the target image and all four MIF
payloads before updating the copied authenticated fit. There is no resident
arcade selector, HEX5 command channel, retry, pacing, or UART workaround.

The normal programs accept PS/2 input directly. Snake, Runner, and Tic-Tac-Toe
use `frog_uart_puts_if_active()`, which rechecks terminal-active status while
waiting for each byte, so SW9=0 cannot block their initial VGA draw or game loop.
Raw FTDI application input uses the existing
Terminal view and its explicit SW9 instructions. The Games view links directly
to that view and states that only its `Send to application` field captures
laptop input. After #164 is
fixed, these same registered images can use the existing UART Load action without
FPGA reprogramming; no new software or FPGA architecture is required.

## Application Terminal

Entering terminal mode requires an established debug connection and instructs
the user to change SW9 only while idle. The controller closes packet debug,
opens the existing `SerialTerminal`, and exposes raw read/write byte buffers.
All debug/board/programming actions are disabled while terminal mode is active.
Exit closes the raw port; the user returns SW9 to zero and reconnects explicitly.
No terminal input becomes a debug packet or memory write.

## HTTP API

Read-only routes are `/api/health`, `/api/state`, `/api/diagnostics`, and
`/api/vga/font`.
Mutation routes are fixed beneath `/api/ports`, `/api/connect`,
`/api/disconnect`, `/api/ping`, `/api/cpu`, `/api/memory`, `/api/board`,
`/api/vga`, `/api/games`, `/api/live`, `/api/program`, `/api/fpga`, `/api/terminal`,
`/api/logs`, and `/api/operation`. Long actions return HTTP `202`; completed
immediate state changes return `200`; invalid state/input returns `400`; busy
returns `409`. Unknown paths never map to arbitrary functions or commands.

## Validation

Hosted:

```text
python -m unittest tools.uart_ctrl.test_uart_ctrl tools.uart_ctrl.test_uart_gui -v
python tools/uart_ctrl/uart_gui.py --help
python tools/uart_ctrl/uart_gui.py --no-browser
```

The controller tests cover canonical board burst reads, memory state gating,
explicit VGA halt/capture/resume behavior, exact font metadata, CRC failure/no
retry, session invalidation, operation exclusion, builder routing, raw terminal
mode, live-update floor, shared progress events, HTTP security, and
remote-dependency-free assets.

Physical acceptance uses a DE10-Lite and explicit port. Record ping, CPU
controls, board/MMIO reads/writes, VGA view, terminal, and safe FPGA actions that
can be exercised. A UART Load failure caused by #164 remains a failure and is
recorded at its exact region/word; it is never retried into a claimed pass.
