# F.R.O.G Overview

FROG is a compact RV32I computer system built for simulation, software
development, and deployment on a DE10-Lite FPGA board. It brings the processor,
memory and MMIO, UART debug, PS/2 keyboard input, VGA text display, verification
environments, software images, and project tools together in one reviewable
repository.

Use this page to understand the system at a glance and choose where to go next.

## Interactive Source-To-FPGA Atlas

Follow the checked-in `fpga-demo` program from source selection through compilation, linking, simulation, FPGA realization, loading, startup, and visible VGA execution. Select a stage to highlight its files, hover for a short explanation, or click a file to inspect the complete source from the same repository revision used to generate this site.

The atlas is maintained entirely as diffable text: Markdown and HTML/CSS/JavaScript, with XML-based SVG allowed for vector graphics. It does not depend on static PNG or other raster snapshots.

[[frog-execution-atlas]]

## What FROG Does

FROG runs freestanding RISC-V software on a small CPU and exposes the platform
through memory-mapped peripherals. The same architectural contracts connect the
RTL, verification environments, software platform, and physical FPGA build so
that behavior can be developed in simulation and then exercised on the board.

Major project capabilities include:

- An RV32I CPU with instruction and data memory.
- Board-visible switches, keys, LEDs, and seven-segment displays.
- UART-based debug and software-image loading.
- PS/2 keyboard input and VGA text output.
- Regression, reference-model, and system-level verification.
- Builder-owned flows for software images, simulation, FPGA work, statistics,
  and Wiki publication.

## Where To Go Next

| If You Want To... | Start Here |
| --- | --- |
| Understand the product goals and project-wide documents | [Project](project/README.md) |
| Learn the system structure and shared contracts | [System Architecture](project/system-architecture.md) |
| Look up a project term or acronym | [FROG Project Dictionary](project/dictionary.md) |
| Explore RTL, DV, software, FPGA, or tool documentation | Follow the relevant area in [Areas](#areas) |
| Understand the clean-rebuild plan and target capabilities | [Issue Outline](issues/50-issue-outline.md) and [Final Project Capabilities](issues/final-project-capabilities.md) |

## Areas

| Area | Canonical Content |
| --- | --- |
| [Project](project/README.md) | Product requirements, project methodology, architecture, terminology, and repository layout. |
| [Issues](issues/README.md) | Issue lifecycle, ordered outline, issue template, and final capability target. |
| [DevOps](devops/README.md) | GitHub workflow, CI/runner policy, and Python builder contract. |
| [RTL](src/rtl/BKM-RTL.md) | RTL BKM, high-level architecture, module specifications, and interface ledger. |
| [DV](src/dv/BKM-dv.md) | Verification methodology, verification plan, testbench, and regression documentation. |
| [Software](src/sw/BKM-sw.md) | Software platform methodology, software-image specifications, and program contracts. |
| [FPGA](src/fpga/BKM-fpga.md) | FPGA flow and DE10-Lite board integration documentation. |
| [Tools](tools/BKM-tools.md) | Tool methodology and requirements/specifications for project tools. |

## Documentation And Contribution Policy

The checked-in `wiki/` tree is the source for FROG product documentation and
the generated GitHub Pages site. It should preserve the contracts that readers,
contributors, and future issues need without requiring private or chat-only
context.

- Keep BKMs general and concise; put detailed interface contracts in the
  relevant specification when the detail is concrete.
- Prefer updating an existing parent BKM or specification over creating a
  placeholder leaf page.
- Do not publish generated appendices or source mirrors unless they are
  explicitly curated.
- Keep generated HTML under `workdir/` or in CI Pages artifacts, never as
  checked-in source.
- Treat the GitHub repository Wiki as pointer-only; this tree feeds the
  generated GitHub Pages site.
