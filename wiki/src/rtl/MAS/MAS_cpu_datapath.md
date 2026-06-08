# Module Architecture Specification: CPU Datapath

Purpose: scaffold the grouped CPU datapath architecture contract for fetch, decode, execute, memory access, load/store, and writeback.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Datapath role | What architectural and pipeline behavior is owned by the datapath. |
| Stage inventory | Fetch, decode, execute, memory access/load-store, and writeback responsibilities. |
| Public interface | Inputs/outputs between CPU top, control, memory subsystem, CSR, and trace/retirement. |
| Pipeline records | Stage records, valid/kill/stall behavior, and naming conventions. |
| Data flow | PC, instruction, operands, immediates, ALU results, load/store data, and writeback data. |
| Verification hooks | Retired-instruction trace, scoreboard visibility, hazards, and software-image tests. |

## Retire Dataflow Contract

The datapath MAS should identify how the committed instruction record is built.

| Contract Item | Placeholder Notes |
| --- | --- |
| Commit stage | Which pipeline stage emits committed instruction fields. |
| PC/instruction source | Which staged signals become the retire PC and instruction. |
| Register writeback | How destination, enable, and data are captured after x0 and kill rules. |
| Memory effect | How load/store/MMIO side effects are represented for scoreboard comparison. |
| Kill handling | Which valid/flush/stall/kill inputs suppress retire events. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |
