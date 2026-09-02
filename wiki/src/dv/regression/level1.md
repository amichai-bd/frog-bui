# Level 1 Platform Regression

Level 1 is the broader platform review-confidence suite. It includes Level 0 and
adds structured-DV compile, software-image contracts, and executable SoC
software. Its 4380-second planning budget equals the sum of all eighteen
expanded per-test timeouts; individual timeouts remain the enforced limits.

```text
python tools/build/frog_builder.py -regression -level level1
```

| Label | Purpose |
| --- | --- |
| `uart-host-smoke` | Inherited UART host/control simulation. |
| `mmio-register-smoke` | Inherited directed MMIO simulation. |
| `csr-trap-smoke` | Inherited CSR/trap/counter/`mret` component simulation. |
| `regfile-structure-smoke` | Inherited focused register-file structural component simulation. |
| `ps2-keyboard-smoke` | Inherited PS2 receiver/FIFO/MMIO simulation. |
| `vga-display-smoke` | Inherited VGA storage/pixel/timing simulation. |
| `cpu-rv32i-smoke` | Inherited architectural CPU simulation, including flushed-illegal suppression. |
| `cpu-rv32i-conformance-level0` | Inherited six-program base RV32I conformance set. |
| `cpu-dv-compile` | Compile the structured CPU/SoC testbench. |
| `cpu-rv32i-conformance-level1` | Execute hazards, wrong-path suppression, and illegal/reserved legality programs. |
| `cpu-software-image-contract` | Build and execute the `c-smoke` platform/console self-check with retire, signature, and VGA oracles. |
| `mmio-basic-soc-software` | Execute MMIO software through CPU/memory/MMIO RTL. |
| `illegal-trap-runtime-soc-software` | Build and execute all six CSR encodings plus three illegal traps, independent retire checking, signature, and LEDR result. |
| `vga-pixel-soc-software` | Build and execute the VGA demo with image, retire, memory, pixel, blanking, sync, and CDC-status oracles. |
| `console-demo-soc-software` | Build and execute the console demo with serialized PS2/UART Set-2 input, malformed-entry recovery, pending-event ownership, event-level source alternation, retire, signature, text/color, and final-state oracles. |
| `hello-name-soc-software` | Run the minimal stdio program on two SoCs, type `Ada` through serialized PS/2 and packet-UART paths, and compare retire, signature, prompt, echo, and greeting. |
| `tetris-game-soc-software` | Start from the inert landing page, run the deterministic five-O opening through serialized packet-UART Set-2 input, prove action keys do not score, and check hard drop, one-time lock scoring, two-line clear, next preview, level, and live VGA state. |
| `uart-application-input-soc-software` | Serialize one application-input packet through the real dispatcher/FIFO/MMIO path, require CPU retirement before/during/after consumption, and exclude host-memory, halt, and reset-PC activity. |

A clean expanded Level 1 run selects eighteen entries and all eighteen execute
and pass. The stable `cpu-software-image-contract` label now supplies real
CPU/SoC execution evidence.

Real execution needs ModelSim/Questa and a RISC-V compiler. If the compiler is
available only in WSL, build the image there; Windows simulation accepts only a
generated image whose selector manifest, source units, public headers, linker
script, current memory map, and artifacts pass SHA-256 verification.
Missing/invalid inputs remove stale success output. An absent
native compiler may trigger that verified fallback; compile failures do not.

Executed runs write `workdir/regression/level1/summary.json`, `summary.md`, and
per-test logs. The suite is fail-fast and diagnostics retain label, selector,
command, reason, config, software-image artifacts, and next debug surface. Run
Level 1 nightly, before milestone integration, or before merge for changes that
cross RTL, DV, software, and builder boundaries.
