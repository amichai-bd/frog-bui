---
name: wiki-spec-writer
description: >-
  Write and update FROG product specs under wiki/. Use when an issue creates or
  modifies wiki specs, BKMs, MAS/HAS files, or tool PRD/spec documents.
---

# Wiki Spec Writer

## When To Use

- An issue references `wiki/` specs to create, extend, or correct.
- Behavior changes need matching spec updates in the same PR.
- A new directory or subsystem needs an ownership note or placeholder spec.

## Governing BKMs And Specs

Read the BKM that governs the discipline you are documenting before editing its
specs:

- `wiki/issues/BKM-issues.md` — issue lifecycle, labels, and backlog policy.
- `wiki/devops/BKM-gh.md` — DevOps, CI, and runner policy.
- `wiki/src/rtl/BKM-RTL.md` — RTL philosophy and coding style.
- `wiki/src/rtl/MAS/BKM-MAS.md` — MAS authoring methodology and required module
  sections.
- `wiki/src/dv/BKM-dv.md` and `wiki/src/dv/tb/BKM-tb.md` — DV and testbench.
- `wiki/src/sw/BKM-sw.md` — software platform.
- `wiki/src/fpga/BKM-fpga.md` — FPGA flows.
- `wiki/tools/BKM-tools.md` — tools.
- `wiki/project/root-layout.md` — canonical paths for every spec.

## Rules

1. Read the governing BKM for the discipline before editing specs.
2. Do normal issue edits from the dedicated Codex worktree under `worktrees/`
   described by `AGENTS.md` and `wiki/devops/BKM-gh.md`.
3. Keep specs in the canonical paths from `wiki/project/root-layout.md`.
4. Do not create `wiki/workshop/` in the clean-rebuild target.
5. Prefer updating existing scaffold files over inventing parallel documents.
6. Separate user intent (`PRD.md`) from technical contracts (`specs.md`) for tools.
7. State placeholder status explicitly when content is not final yet.
8. Keep project-wide RTL style rules in `wiki/src/rtl/BKM-RTL.md`; HAS/MAS, DV,
   FPGA, tool, and workflow documents may own discipline-specific contracts but
   must cross-reference rather than redefine conflicting general rules.

## Spec Quality Checklist

- Purpose and scope are clear.
- Interfaces, artifacts, or commands are named concretely.
- Validation or acceptance criteria are present when behavior is claimed.
- Cross-links to related BKMs and MAS/HAS files are included.

## Conflict Handling

If this skill, the governing BKM, and the issue disagree, update them together
in the same PR or record the conflict as a blocker on the issue.

## Output Expectations

- Spec edits land in the same PR as related implementation changes.
- Issue and PR bodies name the concrete `wiki/` paths touched.


## Canonical Memory-Map Rule

Memory-map documentation points to `cfg/memory_map.yaml` and
`wiki/cfg/memory-map.md`. Numeric tables are explanatory snapshots, never a
co-equal source. Keep behavior in its owning HAS/MAS/BKM and document the exact
check/generation commands when shared values change.
