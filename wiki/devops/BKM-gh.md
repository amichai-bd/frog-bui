# GitHub And DevOps Best Known Methodology

Purpose: define the Git, GitHub, CI, and agent-workflow philosophy used by the FROG workshop.

## Philosophy

The workshop is designed for long-running AI agent work. DevOps structure should
give agents context, focus, branch isolation, and clear success criteria. Issues,
branches, PRs, CI, and reviews are not bureaucracy; they are how the project
keeps memory and avoids uncontrolled drift.

Every issue should define what success means. Every PR should explain which
issue it closes and which specs it follows or updates.

## Issue Driven Work

| Rule | Expected Implementation |
| --- | --- |
| Every change has an issue | Code, wiki/specs, tools, tests, and workflow changes should trace to an issue. |
| Issues reference specs | Issues name the relevant `wiki/` project spec paths. |
| Success criteria are explicit | Issues state validation, expected behavior, and acceptance criteria. |
| Scope is bounded | Issues say what is in scope and what is intentionally deferred. |
| Agile spec evolution | Issues may create, extend, refine, correct, or validate specs as implementation evolves. |

## Agent Branch Discipline

| Rule | Expected Implementation |
| --- | --- |
| Focused branch | Each task uses a feature branch tied to the issue. |
| No main edits | Normal agent work does not happen directly on `main`. |
| Clean handoff | Status, validation, known gaps, and next steps stay visible in issues/specs/PRs. |

This branch discipline keeps review scope clear and makes long debug loops
recoverable.

## GitHub Flow

| Step | Expected Behavior |
| --- | --- |
| Issue | Select or create a scoped issue with spec references and success criteria. |
| Branch | Create a focused branch from current `main`. |
| Work | Update specs, implementation, tests, tools, and wiki content as needed by the issue. |
| Validate | Run the relevant local builder, tool, or CI checks, or document why a check is blocked. |
| PR | Open a PR that references specs and closes the issue. |
| Review | PRs require review/approval before merge; self-approval is allowed only if repo policy permits it. |
| CI | Native GitHub Actions checks must pass for hosted flows; optional self-hosted runners are only for licensed/local FPGA flows. |
| Merge | Merge according to project policy while preserving useful history. |

## CI And Runner Policy

GitHub-native CI is the default. Hosted runners should cover checks that do not
require local licenses, hardware, or board access. Self-hosted runners are
optional for Quartus, Questa, FPGA programming, board access, or licensed
flows.

CI should help agents by producing clear failures, logs, artifacts, and policy
checks. A failing check should point to the broken command or policy, not hide
the reason in opaque automation.

## PR Policy Expectations

| Requirement | Expected Evidence |
| --- | --- |
| Issue closure | PR body includes `Closes #<issue>` or equivalent. |
| Spec reference | PR body names concrete `wiki/` paths. |
| CI pass | Required GitHub checks pass before merge. |
| Review/approval | PR receives required approval before merge. |
| Drift handling | Behavior changes update the relevant specs in the same PR or justify no spec change. |

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Untracked work outside issues | Loses context for future agents. |
| Direct `main` edits | Breaks review flow. |
| PR without spec references | Breaks spec-driven development. |
| CI only on self-hosted machines | Blocks normal GitHub review and Pages/statistics flows. |
| Vague success criteria | Agents cannot know when to stop. |

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Issue discipline | Issue has scope, success criteria, validation, and spec references. |
| Branch discipline | Work happened on a focused issue branch. |
| PR discipline | PR closes the issue, references specs, and passes required checks. |
| CI discipline | Hosted CI covers normal checks; self-hosted is reserved for justified flows. |
| Spec discipline | Specs and implementation remain aligned. |
