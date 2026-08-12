# FROG Product Requirements Document (PRD)

## TLDR

This page is about Project PRD. This page define the product requirements for rebuilding FROG.

This is a product-requirements page: it explains user goals and acceptance intent before the technical spec turns those goals into interfaces and commands.


Purpose: define the product requirements for rebuilding FROG.

## Users

| User | Need |
| --- | --- |
| Human owner | A readable project that can be reviewed, demoed, and evolved. |
| Workshop agent | Enough issue/spec context to implement each slice without private chat history. |
| Reviewer | Clear contracts, validation evidence, and small PRs. |

## Goals

- Rebuild a small RV32I-based FPGA system through ordered, reviewable issues.
- Keep specs, source, validation, and GitHub workflow aligned in the same repo.
- Produce a generated GitHub Pages wiki from checked-in Markdown.
- Support simulation-first development, then FPGA validation where hardware is
  genuinely required.

## Non-Goals

- Mirroring every source file in prose.
- Keeping placeholder pages that do not add contract value.
- Treating the GitHub Wiki as a second documentation source.
- Replacing review evidence with chat context.

## Acceptance Lens

The project is healthy when a new contributor can start from `README.md`,
follow the issue sequence, find the governing BKM/spec, run the named
validation command, and understand what changed from the PR evidence.
