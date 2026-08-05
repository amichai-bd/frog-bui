# Project

## TLDR

This section explains what FROG is, how the clean rebuild is organized, and
which project-wide contracts guide its implementation.

Use it as the starting point for product intent, system structure, repository
layout, and the spec-driven development methodology. Detailed RTL, DV,
software, FPGA, DevOps, and tool contracts live in their respective sections.

## What This Section Owns

The Project section connects the final-project goals to the technical and
organizational structure used to deliver them. It defines the shared context
that discipline-specific documents build upon without duplicating their
detailed requirements.

| Document | Use It For |
| --- | --- |
| [Project PRD](PRD.md) | Product goals, users, non-goals, and the project-level acceptance lens. |
| [System Architecture](system-architecture.md) | Subsystem relationships, cross-discipline contracts, and the shared memory-map view. |
| [Root Layout](root-layout.md) | Canonical repository paths and ownership boundaries. |
| [Project BKM](BKM-project.md) | Spec-driven development, artifact ownership, and project-wide review expectations. |

## How To Navigate

Begin with the PRD when evaluating project purpose or scope. Use the system
architecture before changing behavior that crosses RTL, DV, software, FPGA, or
tools. Consult the root layout before adding files or directories, and use the
Project BKM when deciding whether intent belongs in an issue, BKM, spec, or
source file.
