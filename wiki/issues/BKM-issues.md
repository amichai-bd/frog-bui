# Issue Best Known Methodology

Purpose: define how the 50 ordered GitHub issues drive the FROG clean
rebuild from planning through reviewed closure.

## Backlog Contract

`wiki/issues/50-issue-outline.md` is the bootstrap sequence and must contain
exactly 50 numbered issue slots. GitHub issue bodies are the source of truth for
the active scope, acceptance criteria, labels, and status of each slot.

Work proceeds in numeric order. A later issue may start only after the preceding
issue is closed, unless the later issue records the dependency blocker and the
reason for the exception. Do not create a parallel or expanded workshop backlog
to bypass this sequence.

## Issue State Flow

| State | GitHub Evidence | Entry Condition | Exit Condition |
| --- | --- | --- | --- |
| Open | Issue is open and has `state:open`. | Issue body is complete and dependencies are satisfied or named. | A focused branch exists and active work starts. |
| InProgress | Issue is open and has `state:in-progress`. | Governing specs, BKMs, and required skills have been read. | Validation is complete enough to open a PR, or a blocker is recorded. |
| InReview | Issue is open and has `state:in-review`. | A focused PR links the issue and required evidence. | Required CI/policy checks and approval are complete. |
| Closed | Issue is closed and has `state:closed`. | The PR is merged and the closure comment is present. | Final state. |

Only one `state:*` label may be present. Native GitHub open/closed state remains
authoritative if it conflicts with a label. Projects-field automation is
deferred; labels plus the self-contained issue body are the current contract.

## Label Taxonomy

| Dimension | Expected Labels | Rule |
| --- | --- | --- |
| Workshop | `workshop`, `ordered` | Apply both to all 50 rebuild issues. |
| State | `state:open`, `state:in-progress`, `state:in-review`, `state:closed` | Apply exactly one and update it at each transition. |
| Milestone | `MS1-v0.1`, `MS2-v0.5`, `MS3-v0.8`, `MS4-v0.9`, `MS5-v1.0` | Apply exactly one according to `50-issue-outline.md`. |
| Discipline | `discipline:project`, `discipline:devops`, `discipline:rtl`, `discipline:dv`, `discipline:sw`, `discipline:fpga`, `discipline:tools`, `discipline:wiki` | Apply every discipline materially changed by the issue. |
| Runner need | `runner:none`, `runner:hosted`, `runner:self-hosted` | Apply exactly one; use self-hosted only for licensed tools, hardware, or board access. |
| Blocker | `blocked` | Apply only while progress or review is blocked; explain the blocker in the issue. |

GitHub milestones may mirror the five milestone labels later. Until milestone
objects or Projects automation are introduced, the labels above are sufficient
and must stay aligned with the issue body.

Workshop, state, and milestone labels apply across the imported backlog.
Discipline and runner labels must be finalized no later than the transition to
InProgress, when the issue scope and required validation have been reviewed.

## Required Issue Body Order

Every issue uses `wiki/issues/template.md` and keeps these sections in order:

1. Tracking
2. Spec References And Spec Action
3. Required Change Or Feature
4. Affected Areas
5. In Scope
6. Out Of Scope
7. Success Criteria And Tests
8. Generated Artifacts
9. Handoff
10. Closure Comment

The spec section names existing specs, specs to create or modify, any no-change
rationale, governing BKM paths, and required repo-local skill or rule paths.
Validation commands must be concrete. If a command cannot run, record the exact
blocker and the evidence gathered instead.

## Agent Workflow Per Issue

1. Read the issue body, every referenced `wiki/` file, governing BKM, and
   required skill completely.
2. Confirm the prior ordered issue is closed and set the current issue to
   InProgress.
3. Create one focused branch tied to the issue; do not perform normal work on
   `main`.
4. Update specs and implementation together when behavior changes.
5. Run the issue validation commands and record relevant generated artifacts as
   source, ignored local output, or CI artifacts.
6. Open one focused PR that follows the PR policy and moves the issue to
   InReview.
7. After approval, passing required checks, and merge, add the closure comment,
   set the issue to Closed, and close it.

## PR And Closure Evidence

A PR must:

- Close exactly the relevant issue unless the PR explains an approved exception.
- Name concrete governing or modified `wiki/` paths.
- Summarize the bounded change and any intentional deferral.
- Include validation commands and results.
- Identify generated artifacts and confirm ignored outputs are not committed.
- Pass required CI and policy checks.
- Receive required review approval before merge.

Before closure, comment on the issue with concise answers to:

- What went well?
- What was difficult?
- How was it resolved?
- What follow-up gaps, blockers, assumptions, or next-issue impacts remain?

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Work without an ordered issue | Loses rebuild traceability. |
| Direct edits on `main` | Breaks review and isolation. |
| Vague or implicit validation | Prevents a reviewer from deciding whether the issue is complete. |
| Labels as the only source of scope | Labels cannot replace a self-contained issue body. |
| Closing without the handoff comment | Future agents lose implementation context. |
| Inventing alternate directory names | Later issues cannot find the expected files. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/issues/overview.md` | Spec ownership model and discipline map. |
| `wiki/issues/50-issue-outline.md` | Exactly 50 ordered issue slots. |
| `wiki/issues/final-project-capabilities.md` | End-state capability contract. |
| `wiki/issues/template.md` | Required issue body structure. |
| `wiki/issues/BKM-issues.md` | This file: lifecycle, labels, workflow, and closure policy. |

Do not create `wiki/workshop/` in the clean-rebuild target. Workshop planning
belongs in GitHub issues and the `wiki/issues/` product files above.

## First Validation Issues

| Area | Issue | Expected Outcome |
| --- | --- | --- |
| Issue lifecycle and labels | 02 | Labels, template, PR policy, and state flow validated. |
| Issue import and workflow audit | 44 | Imported bodies, labels, and workshop page behavior reviewed. |
| Planning gap audit | 43 | Detailed issue bodies and planning gaps closed before v1.0. |

## How Issues Should Reference This BKM

Name `wiki/issues/BKM-issues.md` when an issue changes lifecycle policy,
labels, template structure, closure evidence, or backlog discipline. Point to
the specific governed path being created or modified rather than restating the
whole workflow in the issue body.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Backlog | `50-issue-outline.md` still has exactly 50 ordered slots. |
| Body | All template sections are present in the required order. |
| Metadata | State, milestone, discipline, runner, and blocker metadata follow this policy. |
| Scope | In-scope and out-of-scope boundaries were honored. |
| Validation | Commands and results are recorded, or the exact blocker is documented. |
| Spec trace | Issue and PR name concrete `wiki/` and BKM paths. |
| Review | Required checks and approval completed before merge. |
| Closure | The final issue comment records outcome, difficulty, resolution, and handoff. |
