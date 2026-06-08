# Trace And Logging

Purpose: scaffold the DV trace, log, and failure-debug contract.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Trace sources | Monitors, trackers, reference model, scoreboard, and DUT-visible events. |
| Log format | Required fields for useful automated and human debug. |
| Artifact policy | Which traces are generated artifacts and where they belong. |
| Failure context | Minimum information required when a check fails. |
| Post-processing | How traces can feed statistics, dashboards, or review artifacts. |

## CPU Commit Trace Requirements

CPU reference-model mismatches should be debugged from the committed-instruction
stream. Logs and traces should include enough information to identify the first
architectural divergence without requiring private pipeline waveform inspection.

| Field | Required Use |
| --- | --- |
| Commit index | Ordered event number used to align DUT and reference model. |
| PC and instruction | Identifies the committed operation that diverged. |
| Expected event | Reference-model register, memory/MMIO, trap, and status fields. |
| Actual event | RTL retirement tracker fields for the same commit index. |
| Suppressed events | Optional debug counters for flushed/killed/speculative work, not scoreboard pass/fail events. |
