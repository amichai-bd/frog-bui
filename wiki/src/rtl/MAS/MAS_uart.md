# Module Architecture Specification: UART

Purpose: define UART and UART debug/control RTL ownership.

The UART group owns RX/TX bit timing, packet framing, command decode, response
generation, UART-control MMIO, and CPU/platform debug integration.

## Contracts To Fill

| Area | Contract |
| --- | --- |
| Interface | Serial pins, clocks/resets, packet streams, control/status, and MMIO/debug access. |
| Behavior | RX/TX datapaths, framing errors, malformed packets, overflow, timeout, and recovery. |
| DV hooks | UART component tests, BFM/driver/monitor behavior, scoreboards, and SoC checks. |

## Status

Skeleton. Fill concrete protocol fields and behavior in the UART implementation
issue.
