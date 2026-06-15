# Issue Best Known Methodology

Purpose: define how GitHub issues drive the FROG clean rebuild.

## Philosophy

Issues are the ordered work plan. Each issue should be bounded enough for a human
plus agent to start, validate, hand off, and close without hidden context.

## Issue State Flow

| State | Meaning |
| --- | --- |
| Open | Ready to start or waiting on dependencies. |
| InProgress | Actively being worked in a focused branch/worktree. |
| InReview | PR open and awaiting review/CI. |
| Closed | Merged, validated, and commented with handoff notes. |

## Required Issue Content

| Section | Expected Content |
| --- | --- |
| Spec references | Existing `wiki/` paths to read and any specs to create or modify. |
| Required BKMs | Discipline BKMs that govern the work. |
| Required skills | Repo-local `.agents/skills/` files when applicable. |
| Scope | In-scope and out-of-scope boundaries. |
| Success criteria | Concrete validation and acceptance checks. |
| Handoff | Follow-up gaps, blockers, and next-issue impacts. |

## Agent Workflow Per Issue

1. Read the issue body completely.
2. Read every referenced file under `wiki/`.
3. Work in an assigned `worktrees/agent<n>/` checkout on a focused branch.
4. Update specs and implementation together when behavior changes.
5. Run issue validation or document the exact blocker.
6. Open a PR that references specs and closes the issue.
7. Comment on the issue with what went well, what was difficult, and how it was resolved.

## Traceability Rules

| Rule | Expected Evidence |
| --- | --- |
| One issue, one PR | Each issue lands through a focused PR unless the issue explicitly says otherwise. |
| Spec alignment | Behavior changes update the relevant `wiki/` specs in the same PR. |
| No hidden context | Important decisions move from chat into issues, specs, or PR bodies. |
| Ordered progression | Work through imported issues in numeric order unless a dependency blocks progress. |

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Work without an issue | Loses rebuild traceability. |
| Direct edits on `main` | Breaks review and isolation. |
| Closing without a handoff comment | Future agents lose context. |
| Inventing alternate directory names | Later issues cannot find the expected files. |

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Scope | Issue in-scope/out-of-scope honored. |
| Validation | Success criteria run or blocker documented. |
| Spec trace | PR names concrete `wiki/` paths. |
| Layout discipline | New files use paths from `wiki/project/root-layout.md`. |
