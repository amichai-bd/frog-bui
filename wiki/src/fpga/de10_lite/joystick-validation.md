# Joystick Validation And Workflow Record

This is the evidence companion to the [joystick wiring/API/game guide](joystick.md)
for [issue #267](https://github.com/amichai-bd/frog-bui/issues/267).
The [GUI input audit](../../../tools/uart-gui/input-regression-audit.md) owns the
layout reproduction and application-by-application keyboard evidence.

## Retrospective Workflow Exception

On 2026-09-07 the human explicitly approved restoring the canonical issue/PR/
worktree workflow after physical acceptance. Initial implementation and tests
were a human-guided hardware experiment in the primary checkout on
`feature/joystick-support`, before this issue or an issue worktree existed.
This was an exception, not compliance with the normal start-of-issue sequence.
It does not expand or bypass the 50-slot ordered backlog; the ordered CI-policy
slot is unaffected. The issue records the approval and scope.

The preserved commits are `788cbbd` (analog X/Y), `b42829b` (button),
`2d9ba40` (reusable software input/Snake), and `bffb721` (GUI keyboard layouts,
Tic-Tac-Toe controls/rendering and stable-center fix). The last checkpoint
made the primary checkout clean without discarding or rewriting prior work.
The new `codex/issue-267-joystick-support` branch was created from freshly
fetched `origin/main` at `3c5247f` in
`worktrees/issue-267-joystick-support/`, then fast-forwarded to `bffb721`.
A tree comparison proved the implementation identical. Subsequent PR preparation,
documentation, validation and commits occur in that worktree. Only the issue
branch is published. Required CI and independent approval precede any merge;
issue closure and worktree cleanup remain deferred.

## Accepted Physical Evidence (2026-09-07)

- The human wired 3.3 V/GND, A0/X, A1/Y, D2/AB7/SW and an external 10k pull-up.
  Measured SW is approximately 3.3 V released and 0 V pressed.
- After a builder-owned full compile and authenticated safe programming,
  COM5 ping and three-word UART reads succeeded. Human-provided live readouts:

  | Position | X | Y | Button |
  | --- | --- | --- | --- |
  | Released at the sampled position near center | 0x544 = 1348 | 0x553 = 1363 | 0 |
  | X deflected and button pressed | 0xABD = 2749 | 0x54B = 1355 | 1 |

  The retained safe-program report records one USB-Blaster [USB-0], target
  10M50DAF484/JTAG ID 0x031050DD, configuration succeeded, operations succeeded,
  and zero errors at 14:20:43 local time. Its path in the primary checkout is
  `workdir/fpga/rv_cpu/de10_lite/frog-welcome/safe_program/reports/safe_program.json`.
  PR preparation preserves that evidence and does not reprogram accepted hardware.

- The human played Snake with the physical joystick, then verified keyboard
  coexistence and button behavior through the GUI.
- Agent-driven real browser keys traversed GUI -> packet UART -> CPU -> VGA.
  Readback confirmed edited Keren/Ada names, digit moves and single X/O cells,
  Snake direction/pause, Tetris movement/drop/pause/restart/quit, Runner and Math
  controls. This is hardware readback, not a fake server or a unit test.
- Physical Tic-Tac-Toe testing found double steps. One CENTER sample previously
  rearmed movement; a brief neutral interruption could produce 2 -> 8 or 6 -> 4.
  The application now requires 100 ms uninterrupted center before another
  one-cell step. Its new host regression failed before the fix and passed after.
  The corrected software was rebuilt, acknowledged-loaded on COM5 and checked
  through browser input/VGA. The human then reported that implementation and
  physical acceptance looked good.

The agent cannot move the physical stick. Human acceptance above is reported
as human evidence; automated tests and agent-observed digital readback remain
separate. Existing CPU/VGA oracle failures and simulator environment limitations
below are not overridden by acceptance.

## Final Issue-Worktree Validation

Run on 2026-09-07 in the issue worktree, with Windows Python, native Quartus
25.1/ModelSim ASE, WSL RISC-V GCC and Node on PATH. The application and hardware
implementation matches checkpoint `bffb721`; the only source cleanup is removing
one blank line at the end of `joystick.c`. No behavior is changed.
CI now installs Node 22 explicitly and runs the frontend test as a required
step instead of relying on its optional availability in a local Python suite.

| Command (from issue-worktree root) | Fresh result |
| --- | --- |
| `python -m unittest discover -s tools/build -p 'test_*.py'` | PASS, 233 tests, four environment-dependent skips; explicit host C runs below cover the absent native GCC path. |
| `python -m unittest tools.uart_ctrl.test_uart_ctrl tools.uart_ctrl.test_uart_gui tools.fpga.test_de10_lite_project tools.ci_check.test_rtl_structure_check` | PASS, 99 tests, including the real frontend handler harness with Node on PATH. |
| `node tools/uart_ctrl/test_gui_keyboard.cjs` | PASS, all advertised game keys, English/case, non-English physical-letter fallback, focus/click/blur and held-S release. |
| `wsl --cd /mnt/c/git_proj/frog-bui/worktrees/issue-267-joystick-support python3 -m unittest tools.build.test_frog_builder.RegressionRunnerTests.test_platform_library_behaviors_execute_on_host tools.build.test_frog_builder.RegressionRunnerTests.test_software_demo_behaviors_execute_on_host` | PASS, both tests; raw API masks, direction/dead-zone/priority, Snake reversal, Tic names/digits/button/cursor/one-character rendering and 100 ms timing/wrap. |
| `python tools/build/frog_builder.py -bootstrap -tag ci` | PASS. |
| `python tools/build/frog_builder.py -memory_map_check` | PASS; canonical generated consumers match. |
| `python tools/build/frog_builder.py -rtl_compile -simulator` | PASS, 45 structure files / 43 modules, ModelSim vlib/vlog pass. |
| `python tools/build/frog_builder.py -dv_compile` | PASS, source/DV contract check; not a claim of executing every testbench. |
| `python tools/build/frog_builder.py -regression -level level0 -software_toolchain wsl` | PASS, all eight entries including joystick sampler/button/MMIO and six-program RV32I conformance. |
| `python tools/build/frog_builder.py -software_image_sim -selector c-smoke -software_toolchain wsl` | FAIL, same two pre-existing VGA oracles; 52072 reference checks and all joystick API/host oracles pass. |
| `python tools/build/frog_builder.py -software_image_sim -selector hello-name -software_toolchain wsl` | FAIL, same 54 pre-existing VGA oracles; 24368 reference checks, 56 input checks. |
| `python tools/build/frog_builder.py -software_image_sim -selector uart-application-input -software_toolchain wsl` | PASS, 3059 reference checks, 14 input checks, zero errors. |
| `python tools/build/frog_builder.py -software_image_sim -selector tetris-game -software_toolchain wsl` | PASS on this fresh run: 1633 reference checks, 97 input checks, 96 oracles, zero errors. Earlier license/RPC-blocked attempts remain historical evidence. |
| `python tools/build/frog_builder.py -software_image -selector snake-game -software_toolchain wsl` and the same command with `-selector tic-tac-toe` | PASS, both current game images. |
| `python tools/build/frog_builder.py -regression -level level1 -dry_run` and `-level level2 -dry_run` | PLANNED, contracts only; no aggregate Level1/2 execution pass claimed. |
| `python tools/build/frog_builder.py -quartus_full_compile -selector frog-welcome -software_toolchain wsl` | PASS, fresh ADC IP generation, full compile, all ten memory bindings, timing and fitted-source authentication. |
| `python tools/build/frog_builder.py -safe_program -selector frog-welcome -dry_run` | PLANNED, no hardware touched during PR preparation. Earlier real safe programming is recorded above. |
| `python -m unittest tools.wiki_creator.test_execution_atlas tools.wiki_creator.test_wiki_creator tools.wiki_creator.test_basic_session_svg tools.wiki_creator.test_presentation_source_links` | PASS, 42 tests. |
| `python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site` | PASS, generated wiki and link/navigation validation; existing directories without introductory pages remain warnings. |
| `git diff --check origin/main` | PASS after the one EOF whitespace cleanup; no prohibited generated outputs in the diff. |

Fitter confirms ADC=1/2, PLL=1/4, and JOYSTICK_SW_N at AB7 as input,
3.3-V LVTTL, weak pull-up Y. Worst setup/hold/recovery/removal/pulse-width slack
is 6.981/0.147/17.143/0.422/9.330 ns. The builder independently authenticates
the current fitted base. Legacy width/unused and portable ASYNC_REG warnings,
the ADC C0 phase-compensation warning, and incomplete external-I/O constraints
are retained, not suppressed. There is no new joystick timing/fitting failure;
positive internal timing is not a claim of complete external-I/O closure.

The `c-smoke` two-oracle baseline was reproduced before this issue in an
untouched archive of `3c5247f`; the 54 `hello-name` errors were independently
reproduced in the untouched `worktrees/input-baseline` checkout at that same
revision. These failures remain failures requiring reviewer disposition, not
passes justified by physical acceptance. ModelSim ASE also does not evaluate
concurrent assertions; the reported functional tests use executable checks.

Diff review includes two necessary pre-existing harness-contract corrections:
the UART Level0 marker now matches `UART host TB summary:`, and the standalone
PS/2 smoke ties its unused MMIO host request to idle. Both support meaningful
regression execution and are documented in the Level0 spec. No unrelated app
implementation changes are included.

Committed generated consumers are limited to the canonical memory-map-owned
RTL/C/linker regions. Qsys XML, FROG wrappers, software, tests and docs are
source; vendor-generated HDL/QIP, MIF/SOF, databases and reports are not source.
Generated logs live under this worktree's ignored `workdir/issue267-*`,
`workdir/regression/`, `workdir/builder-logs/` and `workdir/fpga/`.

## Earlier Build Checkpoints

The following historical checkpoints predate the programming and physical
acceptance above. Statements that no programming occurred refer only to those
checkpoint runs, not to the final delivered feature. Their original failed
or blocked outcomes are retained.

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
