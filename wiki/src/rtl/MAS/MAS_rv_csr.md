# Module Architecture Specification: rv_csr

## TLDR

This page is about Module Architecture Specification: rv_csr. This page define the CSR module contract for machine CSR state, trap response, counter updates, and CSR read/write legality.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the CSR module contract for machine CSR state, trap response,
counter updates, and CSR read/write legality.

## Purpose

`rv_csr.sv` owns the package-defined machine CSR subset used by the bootstrap
CPU. It does not own instruction decode, ALU behavior, or final retire
qualification; it consumes control/datapath requests and returns CSR data,
illegal status, and redirect decisions.

## Interface

| Port Group | Contract |
| --- | --- |
| Clock/reset | `clk` and active-high synchronous `rst`. |
| CSR request | `t_csr_req csr_req_Q102H` plus `csr_req_valid_Q102H` from execute/control. |
| Trap request | `t_csr_trap_req csr_trap_req_Q102H` for illegal instruction, mret, and trap PC/instruction context. |
| Retire input | `t_retire retire_Q104H` and `retire_valid_Q104H` update counters after commit. |
| Response | `t_csr_resp csr_resp_Q102H` carries read data, illegal access, redirect, and redirect PC. |

## Expected Behavior

CSR reads return the architectural value for package-owned CSRs. CSR writes
apply `t_csr_op`, write masks, and reset values from `rv_pkg.sv`. Illegal CSR
access raises `csr_resp_Q102H.illegal`; trap and mret requests may redirect the
PC according to `mtvec`/`mepc` state.

## Flops And State

CSR architectural state is held in `t_csr_state` and reset to
`CSR_STATE_RESET_VALUE`. Ordinary state flops use `DFF_RST_VAL` or
`DFF_RST_EN`. Counter increments use enable-controlled macro flops. Direct
`always_ff` is not expected for ordinary CSR state.

## Assertions

Expected assertions use `FROG_ASSERT*` macros for known CSR requests when valid,
legal write masks, stable response while stalled, and no redirect with unknown
target.

## Package Dependencies

`rv_csr.sv` imports CSR IDs, reset values, write masks, `t_csr_req`,
`t_csr_state`, `t_csr_trap_req`, `t_csr_resp`, and `t_retire` from
`rv_pkg.sv`.

## DV Hooks

CSR state changes are visible through committed retire events and directed CSR
tests. Counter behavior is checked after issue #17 adds the reference-model and
retired comparison path.

## Known Deferrals

| Deferral | Follow-Up |
| --- | --- |
| Full CSR legal/illegal matrix and trap/mret behavior | Issue #13 and issue #15. |
| Reference-model comparison of CSR side effects | Issue #17. |
