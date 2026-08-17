---
name: sw-platform-coder
description: >-
  Implement FROG platform software: headers, runtime, startup, and image
  assets. Use when an issue touches src/sw/ or the software platform specs.
---

# Software Platform Coder

## When To Use

- An issue creates or extends software under `src/sw/include/frog/`,
  `src/sw/runtime/`, or `src/sw/assets/`.
- Startup, linker, runtime, device APIs, console/input, or display libraries
  change.
- A program or software image artifact contract changes.

## Governing BKMs And Specs

Read before editing covered paths:

- `wiki/src/sw/BKM-sw.md` — software philosophy and platform-stack
  expectations.
- `wiki/src/sw/platform-stack/` — startup, linker, runtime, device APIs,
  console/input, display libraries, program integration, and image artifacts.
- `wiki/src/sw/programs.md` — program definitions.
- `wiki/src/rtl/BKM-RTL.md` and `cfg/memory_map.yaml` — memory-map and MMIO
  contracts the software must match.

## Rules

1. Keep public interfaces in `src/sw/include/frog/`; do not leak private
   runtime details into the public API.
2. Derive addresses and MMIO offsets from the shared memory map, not from
   hard-coded literals.
3. Keep startup, linker, and runtime behavior aligned with the
   `wiki/src/sw/platform-stack/` specs.
4. Treat generated software images and blobs as build output, not source,
   unless a spec declares an asset as committed source.
5. Keep `_start`, stack setup, BSS initialization, linker sections, and the
   selector manifest aligned; derive selector behavior from the raw checked-in
   manifest rather than host-only assumptions.
6. Required image outputs are ELF, map, size, symbols, disassembly, BIN, HEX,
   IMEM BIN/MIF, DMEM BIN/MIF, VGA text BIN/MIF, VGA font BIN/MIF, and the
   generated image manifest. Optional debug tools must not invalidate
   otherwise usable image outputs; if `nm` is blocked, record the diagnostic
   and fall back to `objdump -t`.
7. Compile stable named objects and remove declared prior outputs before a
   rebuild so required artifacts are deterministic and a failed build cannot
   leave a stale successful manifest.
8. Put public MMIO accessors in `src/sw/include/frog/`, derive their addresses
   and masks from the shared register contract, and use volatile accesses with
   explicit-width integer types.
9. Keep the display layout explicit: 80x30 byte-per-cell text, 256 8x16 glyphs,
   foreground/background IRGB nibbles, and four named generated memory outputs.
   Checked-in font/text seeds are source; their generated BIN/MIF files are not.
10. Keep the Issue #25 public split stable: `mmio.h` owns implemented board
    registers, `vga_text.h`/`vga_font.h` own bounded display primitives,
    `font_cp437.h` owns the checked-in asset declaration, and `ps2.h`,
    `keyboard.h`, and `console_input.h` separate raw transport, translation,
    and character polling.
11. Put nontrivial platform helpers in freestanding C sources under
    `src/sw/runtime/`. They use caller-owned state, explicit bounds, no host OS,
    no allocation, and no hidden blocking; selectors that use them must list
    every runtime source explicitly.
12. PS2 software uses the Issue #27 valid/count/error masks and pop-on-read data
    contract. Keep raw entry flags observable, feed only clean scan codes into
    the existing callback-driven translator, reset caller-owned translation
    state after malformed entries, preserve nonblocking polling, and use
    write-one clear helpers that retain the persistent enable bit.
13. Keep the Issue #26 selector set stable: `c-smoke`, `mmio-basic`,
    `vga-pixel-smoke`, `console-demo`, and `fpga-demo`. Every manifest lists
    exact sources and emits IMEM, DMEM, VGA text, and VGA font artifacts from
    one build. `console-demo` remains deterministically callback-fed for host
    unit coverage, while its RISC-V target build polls Issue #27's connected
    PS2 adapter through the nonblocking platform API. UART remains host
    debug/load-facing, and `fpga-demo` behavior and board evidence stay separate.
14. Executable software-image evidence must use the generated image from the
    selector manifest, a declared signature address/value, and explicit public
    side effects. Keep `-prebuilt` diagnostic use hash-verified; a dry-run or
    contract-only descriptor is never target execution evidence.
15. `console-demo` keeps deterministic callback input for host unit coverage;
    its RISC-V build uses the existing nonblocking, state-aware PS2 polling API.
    A SoC test may inject deterministic serialized frames and malformed entries
    through public pins. Do not change `fpga-demo` behavior as part of adopting
    this executable console harness.

16. For FPGA MIF reload, keep the selector name and complete generated-image
    manifest authoritative. The builder may replace IMEM, DMEM, VGA text, and
    VGA font payloads only after their paths/hashes and canonical memory-map
    metadata validate; do not create FPGA-specific program copies or addresses.

## Conflict Handling

If this skill, `wiki/src/sw/BKM-sw.md`, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Build the affected software target and record command and result, or document
  the exact toolchain blocker.
- Run the `c-smoke` builder plan and source-contract unit test when platform
  headers, runtime helpers, or selector inputs change. Target-side self-checks
  are execution evidence only after the CPU/SoC software-image path runs them.
- Run dry-run validation for every affected selector. Hosted CI owns real
  RISC-V builds for all Issue #26 selectors; the host C harness executes the
  three finite demos without claiming CPU/SoC or FPGA execution.
- Update the relevant `wiki/src/sw/` spec in the same PR as the code change.


## Canonical Memory-Map Rule

`memory_map.h` and the linker `MEMORY` block are generated consumers of
`cfg/memory_map.yaml`. Keep API and linker-section behavior hand-owned around
them. Selectors and generated manifests must carry canonical schema/hash/region
metadata; stale metadata is a hard failure.
