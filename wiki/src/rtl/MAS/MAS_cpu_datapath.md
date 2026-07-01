# Module Architecture Specification: CPU Datapath

Purpose: define grouped CPU datapath ownership.

The datapath owns fetch, decode, execute, memory-access, load/store, and
writeback data movement. CPU control owns steering policy; the datapath owns
the staged payloads and values that become architectural effects.

## Retire Dataflow

| Item | Contract |
| --- | --- |
| Commit stage | Identify which stage emits committed instruction fields. |
| PC/instruction source | Identify staged signals used for retire PC and instruction. |
| Register writeback | Capture destination, enable, and data after x0 and kill rules. |
| Memory effect | Represent load/store/MMIO effects for scoreboard comparison. |
| Kill handling | Suppress retire events on invalid, flushed, stalled, or killed work. |

## Status

Skeleton. Fill concrete stage records, module ports, state, assertions, and
validation in the datapath implementation issue.
