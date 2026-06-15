# Wiki And Spec Ownership Overview

Purpose: define where product specs live, how they evolve, and how issues,
BKMs, and discipline specs relate during the 50-issue clean rebuild.

## Product Wiki Root

`wiki/` is the version-controlled product wiki and spec tree for FROG. It is
not a separate workshop meta-directory and it is not a dumping ground for chat
transcripts or private planning notes.

| Rule | Expected Behavior |
| --- | --- |
| Product specs live under `wiki/` | Requirements, architecture, BKMs, MAS/HAS files, tool PRDs, and DV plans all live here. |
| GitHub issues own the work plan | Issue bodies state bounded scope, validation, and handoff for each ordered slot. |
| Source implements the contracts | `src/`, `tools/`, and `cfg/` implement behavior described or refined by `wiki/`. |
| Do not create `wiki/workshop/` | Workshop planning content belongs in GitHub issues and the `wiki/issues/` product files. |

The checked-in scaffold listed in `wiki/README.md` is the expected directory and
file-name map. Later issues should preserve that shape and fill placeholders
rather than inventing parallel trees.

## Agile Spec Evolution

Specs are not completed upfront. They evolve with the ordered issues:

| Stage | Typical Spec State |
| --- | --- |
| Bootstrap | Skeleton files with purpose lines, placeholder sections, and governing BKMs. |
| First implementation | Partial contracts that name interfaces, commands, artifacts, and validation. |
| Maturity | Final or near-final contracts aligned with working source and tests. |
| Audit | Drift review and correction across disciplines before v1.0 handoff. |

An issue may create, extend, refine, correct, or validate specs. If behavior
changes and the spec does not change, the issue or PR must explain why the
existing spec already covers the behavior.

## Ownership Model

| Artifact | Owns | Does Not Own |
| --- | --- | --- |
| Issue | Bounded task, dependencies, validation, acceptance, handoff, and explicit spec/BKM references. | Full discipline methodology or exhaustive behavioral detail. |
| BKM | Philosophy, implementation style, review expectations, anti-patterns, governed paths, and first validation issue pointers. | Every module interface or command flag. |
| Spec | Behavioral contract, architecture, interface meaning, artifact contract, or user-facing requirement. | Day-to-day GitHub workflow mechanics. |
| Source | Implementation that satisfies the issue and referenced specs. | Undocumented behavior that future agents cannot rediscover. |

When methodology changes, update the relevant BKM and reference it from the
issue. When behavior changes, update the relevant spec in the same PR as the
implementation unless a no-change rationale is valid.

## Discipline Map

| Area | BKM | Primary Spec Directories | First Issues To Fill Or Validate |
| --- | --- | --- | --- |
| Issues and backlog | `wiki/issues/BKM-issues.md` | `wiki/issues/` | 02, 44 |
| Project and architecture | `wiki/project/BKM-project.md` | `wiki/project/` | 01, 08, 45 |
| DevOps and GitHub flow | `wiki/devops/BKM-gh.md` | `wiki/devops/` | 02, 07, 35 |
| RTL | `wiki/src/rtl/BKM-RTL.md` | `wiki/src/rtl/HAS.md`, `wiki/src/rtl/MAS/`, `wiki/src/rtl/reference/` | 09, 11 |
| DV | `wiki/src/dv/BKM-dv.md` | `wiki/src/dv/verification_plan.md`, `wiki/src/dv/tests/`, `wiki/src/dv/regression/` | 10, 16, 17, 18 |
| Testbench | `wiki/src/dv/tb/BKM-tb.md` | `wiki/src/dv/tb/` | 16, 17 |
| Software | `wiki/src/sw/BKM-sw.md` | `wiki/src/sw/platform-stack/`, `wiki/src/sw/programs.md` | 19, 25, 26 |
| FPGA | `wiki/src/fpga/BKM-fpga.md` | `wiki/src/fpga/de10_lite/`, `wiki/src/fpga/quartus/` | 31, 32, 33, 34 |
| Tools | `wiki/tools/BKM-tools.md` | `wiki/tools/frog-build-sim/`, `wiki/tools/uart-cli/`, `wiki/tools/uart-gui/` | 06, 23, 29, 46 |

Repository layout for implementation paths is canonical in
`wiki/project/root-layout.md`. BKMs and specs should reuse those names instead
of inventing alternates.

## How Issues Should Reference Specs And BKMs

Every implementation issue should name:

1. Existing `wiki/` specs to read.
2. Specs to create or modify, or a no-change rationale.
3. Governing BKM paths for each discipline touched.
4. Required repo-local skills or root rules when applicable.

Example pattern:

```text
Required BKMs:
- wiki/project/BKM-project.md
- wiki/src/rtl/BKM-RTL.md

Existing specs:
- wiki/src/rtl/HAS.md
- wiki/src/rtl/MAS/MAS_rv_cpu.md

Specs to modify:
- wiki/src/rtl/MAS/MAS_rv_cpu.md
```

Issues should not paste whole BKM sections into the body. They should point to
the BKM and state which governed paths or contracts the issue is filling or
validating.

## Skeleton Spec Expectations

Non-BKM spec files in the scaffold should keep:

- a one-line purpose statement
- placeholder sections for future content
- explicit open questions or deferred decisions when useful
- cross-links to the governing BKM and the first issue expected to fill them

Reference hints under `wiki/src/rtl/reference/` are implementation guides for
early RTL issues. They are not a substitute for HAS/MAS contracts, but they
should be read before issues #9 and #11.

## Related Files

| File | Role |
| --- | --- |
| `wiki/README.md` | Scaffold index and top-level area map. |
| `wiki/issues/50-issue-outline.md` | Ordered 50-issue roadmap. |
| `wiki/issues/final-project-capabilities.md` | End-state capability contract. |
| `wiki/issues/template.md` | Required issue body structure. |
| `wiki/project/root-layout.md` | Canonical repository path contract. |
| `AGENTS.md` | Root agent workflow and layout summary. |
