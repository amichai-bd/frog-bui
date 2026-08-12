# Startup Code

## TLDR

This page is about Startup Code. This page define reset-entry software behavior.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define reset-entry software behavior.

## Contract

| Area | Contract |
| --- | --- |
| Reset entry | `_start` in `src/sw/crt0.S` is the reset entry and hands off to `main`. |
| Stack | `__stack_top` initializes `sp`; the linker reserves 4 KiB down to `__stack_bottom`. |
| Data/BSS | DMEM images preload `.data`; startup clears the word-aligned range `__bss_start` through `__bss_end` before calling `main`. |
| Trap vector | Startup writes the direct `frog_trap_entry` address to `mtvec`; a weak safe loop is used unless a trap-aware image links the runtime entry. |
| Return | A returning `main` enters a deterministic infinite halt loop. |

Startup code must stay freestanding and must not assume host OS services.

The public CSR/trap ABI and executable recovery example are documented in
`wiki/src/sw/platform-stack/csr-and-traps.md`.
