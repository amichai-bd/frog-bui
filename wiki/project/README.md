# Project

## TLDR

The Project section explains the shared documents that define FROG's product
intent, architecture, working methodology, terminology, and repository
structure. Use it when you need project-wide context before moving into RTL,
DV, software, FPGA, DevOps, or tool-specific documentation.

## What This Section Owns

This section is a guide to project-level contracts. The
[F.R.O.G Overview](../README.md) introduces the system and its capabilities;
the documents below explain how its goals, architecture, documentation, and
repository are organized.

| Document | What It Is For |
| --- | --- |
| [FROG Product Requirements Document (PRD)](PRD.md) | Defines the intended users, product goals, non-goals, and high-level acceptance lens. Start here when deciding whether work belongs in the product. |
| [System Architecture](system-architecture.md) | Describes the major subsystems, shared memory map, cross-discipline contracts, and DE10-Lite realization boundary. Read it before changing behavior that crosses project areas. |
| [Project Best Known Methodology](BKM-project.md) | Explains the spec-driven, issue-driven development approach and which artifacts own intent, methodology, behavioral contracts, and implementation. |
| [Root Repository Layout](root-layout.md) | Defines canonical repository paths and ownership boundaries. Consult it before adding or relocating files and directories. |
| [FROG Project Dictionary](dictionary.md) | Gives plain-language definitions for project terms and acronyms, with owning specifications remaining authoritative for exact behavior. |

## Choosing The Right Document

- Use the **PRD** to evaluate product purpose, scope, and user value.
- Use **System Architecture** to understand how subsystems and disciplines fit
  together.
- Use the **Project BKM** for documentation ownership, development methodology,
  and review expectations.
- Use the **Root Repository Layout** to find or place source and specifications.
- Use the **Dictionary** when terminology is unfamiliar, then follow its links
  to the authoritative contract when more detail is needed.

Detailed RTL, DV, software, FPGA, DevOps, and tool contracts remain in their
respective sections rather than being repeated here.
