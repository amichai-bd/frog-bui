# Tool Specification: FROG FPGA Control Center

`frog-uart-gui` launches a local Python HTTP server and a dependency-free web UI.
The implementation lives with the UART backend because it reuses that backend's
interactive connection and application-input objects:

| Path | Contract |
| --- | --- |
| `tools/uart_ctrl/uart_ctrl.py` | Shared command planner, image validation, transport, application-input mapping, packet execution, and response errors. |
| `tools/uart_ctrl/gui_controller.py` | Single-board state, operation exclusion, polling, progress, builder routing, application-input session, and diagnostics. |
| `tools/uart_ctrl/uart_gui.py` | Local HTTP server, fixed API routing, input conversion, local-origin checks, and asset serving. |
| `tools/uart_ctrl/gui/{index.html,app.css,app.js}` | Responsive views and presentation; no remote dependencies or low-level backend behavior. |
| `tools/uart_ctrl/test_uart_gui.py` | Hosted fake-transport/controller/API/asset coverage. |
| `cfg/bin/frog-uart-gui{,.cmd}` | POSIX and Windows launch wrappers. |
| `run_gui.cmd` | Beginner-facing Windows double-click wrapper that delegates to `cfg/bin/frog-uart-gui.cmd`. |

## Launch Contract

From the repository root:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
cfg\bin\frog-uart-gui.cmd
```

On Windows, the beginner-facing equivalent is to double-click `run_gui.cmd` in
the cloned repository root. The wrapper resolves the repository from its own
location, delegates to `cfg\bin\frog-uart-gui.cmd`, and forwards all optional
arguments unchanged. It does not duplicate Python or server startup logic. If
startup fails, it prints the child exit code and pauses so a File Explorer user
can read the error and its exact dependency-install command. Automation may set
`FROG_GUI_NO_PAUSE=1` to preserve the same nonzero exit code without waiting
for input. A user may close the launcher window to stop the local server; if
`cmd.exe` asks `Terminate batch job (Y/N)?` after Ctrl+C, answer `Y`.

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
transport and delegates to the shared interactive hook. The GUI uses the same
`auto`/D2XX/serial resolver as the CLI; both concrete transports expose explicit
`close()` behavior for the retained session.

## State And Operation Model

`GET /api/state` returns `frog.uart_gui.state.v2`. The browser rejects an older
contract with an explicit relaunch/remediation message and continues bounded
HTTP polling so a restarted local server can recover without a page reload.

| Field | Meaning |
| --- | --- |
| `connection` | `disconnected`, `connecting`, `connected`, or `error`; selected port/config, ping implementation ID, and last error. |
| `cpu` | Last acknowledged `running`, `halted`, or `unknown` state plus its evidence basis. Ping does not imply CPU state. |
| `operation` / `busy` | At most one UART, builder, programming, or connection operation is active. |
| `board` / `vga` | Last acknowledged canonical-MMIO snapshot and last manual 80x30 VGA read. |
| `live_update` | Explicit enable, 1..30 second interval, and board-MMIO-only scope. |
| `programs` | Selectors from `frog_builder.SOFTWARE_IMAGE_SELECTORS` and generated-manifest readiness. |
| `games` | Game metadata derived from registered software manifests, including source-accurate accepted keys and on-screen controls. |
| `game_workflow` | Compatible-base readiness, installed selector, verified ready state, next Play path, and packetized Set-2 application-input mode. |
| `host` | Platform, recommended software toolchain, WSL availability, and discovered Quartus capability/path. |
| `memory_map` | Canonical SHA, known addresses, and VGA geometry from `tools.build.memory_map`. |
| `application_input` | Connected packet-input readiness, bounded submitted-text history, acknowledgement count, and output-not-supported declaration. |
| `recent_operations` / `logs` | Bounded structured history used by the UI and Copy Diagnostics. |
| `safety` | No-retry, validated bulk-load, and polling declarations. |

Operations run on background threads so HTTP/UI polling remains responsive.
Starting a second operation returns `busy`. Every completed record is `passed`
or `failed`; a failure includes stable kind/message/remediation,
`automatic_retry: false`, and current phase/region/word/address where known.
Transport or protocol framing/CRC/sequence failures close the debug session and
require explicit reconnect because remaining buffered state is uncertain.

## UART And Board Actions

| UI action | Shared backend behavior |
| --- | --- |
| Connect & Ping | Resolve auto/D2XX/serial, execute the standard `ping` plan, and retain the selected backend only after validation passes. |
| Ping | Execute the standard `ping` plan on the retained transport. |
| Halt / Reset PC / Resume | Standard plans; update CPU state only after an acknowledged response. |
| Read / Write | Standard CLI parser, alignment/byte-enable validation, plan, and response checks against the live target; writes retain an explicit side-effect warning. |
| Refresh Board | One live 11-word burst read from canonical `HEX0` through `VGA_STATUS`; it does not change acknowledged CPU state. |
| HEX/LEDR control | One standard canonical masked write against the live target; HEX also has a novice digit/value control. |
| Capture VGA Snapshot | Live board snapshot plus bounded burst reads covering 600 text words and 1024 font words. The CPU is not halted; a running application can update memory during the non-atomic capture. |

HEX visualization treats the raw eight board outputs as active-low, matching
the DE10-Lite board contract. VGA color treats `[7:4]` as foreground IRGB and
`[3:0]` as background IRGB. The browser rasterizes the returned codepoints with
the captured 256-by-16 live font RAM, bit 0 leftmost, into a 640x480 canvas.
This is a best-effort memory view, not continuous video or one atomic frame;
the physical VGA monitor remains authoritative. If Halt was already
acknowledged before capture, CPU memory is stable and the GUI labels the result
as a coherent memory snapshot; the capture action itself never changes CPU
state.
`GET /api/vga/font` exposes the immutable checked-in startup font plus its
SHA-256 for disconnected fallback and provenance. Snapshot
failures stop immediately and retain the exact phase/address; no read is retried.
SW and KEY are labeled as read-only physical inputs. Foreground/background
selectors write the VGA color register through the existing acknowledged board
write; running software may later replace that application-owned value. The
snapshot UI keeps failures visible and performs no read retry.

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

The Games view discovers `gui.category: game` metadata from registered
software-image manifests. Current cards are `fpga-demo`, `snake-game`,
`dino-game`, `tic-tac-toe`, and `tetris-game`; a selector cannot appear as a
fake card without a registered manifest and validated Set-2 controls.

One Play operation chooses exactly one authoritative path:

- connected board: build the selected software image, execute the accepted
  no-retry UART `load-image` plan, then require Ping;
- disconnected board with an authenticated compatible fit: MIF Reload, safe
  reload-artifact programming, reconnect/Ping, then acknowledged Resume; or
- no fitted base: one-time Full Compile of the selected game, safe full-artifact
  programming, reconnect/Ping, then acknowledged Resume.

There is no automatic fallback after a failed phase. The installed selector is
not ready until deployment, Ping, and CPU-running evidence all pass. Failures
retain phase, remediation, no-retry status, and CPU/board uncertainty.

Every game consumes source-agnostic keyboard events from physical PS/2 or
packet-UART Set-2 input. The focused Games controller captures only the active
manifest whitelist, ignores repeat and browser modifier shortcuts, and sends a
complete acknowledged tap through a bounded serialized queue. On-screen
buttons reuse that endpoint. Ordinary form fields and tabs are never globally
hijacked. Manifest spellings such as `space`, `enter`, and `backspace` normalize
to the same Set-2 keys as browser keyboard events, so focused laptop keys and
on-screen controls cannot diverge. Game output remains VGA/LED-backed, and no
SW9 UART mode exists.

## Packetized Application Input

Keyboard Input requires an established packet connection. Submitted text is
mapped with the same Set-2 table as `interactive-keyboard`; each complete make
or break event is sent as one acknowledged `APPLICATION_INPUT` packet while the
CPU keeps running. The first failure stops the operation. There is no retry,
raw serial mode, SW9 transition, target-output stream, or host-memory write.
CPU application output remains visible through VGA/LED state.

## HTTP API

Read-only routes are `/api/health`, `/api/state`, `/api/diagnostics`, and
`/api/vga/font`.
Mutation routes are fixed beneath `/api/ports`, `/api/connect`,
`/api/disconnect`, `/api/ping`, `/api/cpu`, `/api/memory`, `/api/board`,
`/api/vga`, `/api/games`, `/api/live`, `/api/program`, `/api/fpga`, `/api/input`,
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
live bounded VGA capture behavior, exact font metadata, CRC failure/no
retry, session invalidation, operation exclusion, builder routing, packetized
keyboard input, live-update floor, shared progress events, HTTP security, and
remote-dependency-free assets.

Physical acceptance uses a DE10-Lite and explicit port. Record ping, CPU
controls, board/MMIO reads/writes, VGA view, application input, and safe FPGA actions that
can be exercised. A UART Load failure remains recorded at its exact
region/word and is never retried into a claimed pass.


## Keyboard layout and focus regression coverage

The Games controller preserves ASCII `KeyboardEvent.key` text and case. If the
OS layout supplies a non-ASCII character, a `KeyA`-`KeyZ` physical code maps to
the equivalent English letter (Shift XOR CapsLock controls case). This matches
FROG's English Set-2 decoder. Enter, Space, Backspace and digits retain their
existing mapping. Game manifests still own the accepted-key whitelist; normal
Application Input text fields keep their ordinary browser editing behavior.
Composition, repeats and Ctrl/Alt/Meta shortcuts are not captured. Both focus
and click activate the controller; blur deactivates it and releases held S.

`node tools/uart_ctrl/test_gui_keyboard.cjs` executes the actual shipped
frontend event handlers and queue with only DOM/HTTP boundaries faked. It covers
all five game manifests, every advertised key, uppercase/lowercase, Hebrew
layout physical-letter fallback, Enter/Space/Backspace, focus/reactivation,
modifier/composition rejection and Tetris S press/release. The Python GUI suite
runs it when Node is on PATH (otherwise records an explicit skip).
Controller/protocol tests separately check Set-2 packets and acknowledgements;
software host and SoC tests check decoder/application behavior. Physical
acceptance must additionally inspect GUI-sent input and FPGA VGA state.
