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

## Rules

1. Read the governing BKM for the discipline before editing specs.
2. Keep specs in the canonical paths from `wiki/project/root-layout.md`.
3. Do not create `wiki/workshop/` in the clean-rebuild target.
4. Prefer updating existing scaffold files over inventing parallel documents.
5. Separate user intent (`PRD.md`) from technical contracts (`specs.md`) for tools.
6. State placeholder status explicitly when content is not final yet.

## Spec Quality Checklist

- Purpose and scope are clear.
- Interfaces, artifacts, or commands are named concretely.
- Validation or acceptance criteria are present when behavior is claimed.
- Cross-links to related BKMs and MAS/HAS files are included.

## Output Expectations

- Spec edits land in the same PR as related implementation changes.
- Issue and PR bodies name the concrete `wiki/` paths touched.
