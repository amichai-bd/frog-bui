# ps2_keyboard

Implemented receive-only PS2 keyboard subsystem:

- `ps2_keyboard_rx.sv` synchronizes the external pins, reports synchronized
  falling-clock activity, and decodes 11-bit start/data/odd-parity/stop frames.
- `ps2_keyboard.sv` preserves complete events and per-entry error flags in an
  eight-entry FIFO with pop, clear, and sticky overflow/error/raw-clock status.

The full contract is `wiki/src/rtl/MAS/MAS_ps2.md`. MMIO exposure is owned by
`rv_mmio` and `wiki/src/rtl/MAS/MAS_memory_subsystem.md`.
