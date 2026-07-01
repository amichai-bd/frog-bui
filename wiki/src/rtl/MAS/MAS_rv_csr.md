# Module Architecture Specification: rv_csr

Purpose: define CSR, trap, and counter ownership.

`rv_csr` owns machine CSR state, CSR reads/writes, trap metadata, redirect
response, and retire-visible counters when implemented.

## Contracts To Fill

| Area | Contract |
| --- | --- |
| Interface | CSR command/data records, trap inputs, redirect outputs, and retire hooks. |
| State | Implemented CSRs, reset values, privilege assumptions, and counters. |
| Behavior | Legal/illegal CSR access, trap entry, return behavior if supported, and write masking. |
| DV hooks | CSR directed tests, trap tests, and retire scoreboard fields. |

## Status

Skeleton. Fill concrete CSR set and behavior in the CSR implementation issue.
