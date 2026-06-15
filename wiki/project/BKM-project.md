# Project Best Known Methodology

Purpose: define the project-wide philosophy that FROG is spec-driven, issue-driven, and rebuilt through agile workshop increments.

## Spec Driven Development

FROG specs are version-controlled with the code. They are not external notes and
they are not a one-time waterfall phase. Specs grow, adapt, and align with the
source tree in the same PRs that change behavior.

Every implementation issue should either reference existing specs or update the
specs needed to describe the behavior being created. If a behavior changes and
the spec does not change, the issue or PR must explain why the existing spec
already covers it.

## Workshop Model

| Principle | Expected Behavior |
| --- | --- |
| Agile increments | Each milestone advances specs, RTL, DV, SW, FPGA, DevOps, tools, and wiki/spec content together. |
| Living specs | Specs may start as skeletons, then become partial contracts, then mature into final contracts. |
| Traceability | Issues, PRs, specs, code, and tests remain linked. |
| Rebuildability | A future agent should be able to recreate FROG by following the workshop issues and specs. |
| No hidden context | Important decisions move from chat into version-controlled specs/issues. |

## Clean Rebuild Contract

The workshop target is not just a documentation tree. It is a 50-issue GitHub
workflow that starts from an empty or near-empty repository and ends with a
working FROG project.

The 50 issues create and evolve the whole project surface: `AGENTS.md`,
`.agents/skills/`, specs, BKM files, RTL, DV, software, FPGA
flow, tools, tests, Python builder, CI/CD, GitHub Pages, self-hosted runner guidance,
deployment jobs, generated statistics, dashboards, and user-facing pages.

Issue state is part of the rebuild contract. Work moves visibly through Open,
InProgress, InReview, and Closed so agents and humans can see what is planned,
active, under review, and complete.

The concrete end-state capability contract lives in
`wiki/issues/final-project-capabilities.md`. Workshop issues and milestones
should be decomposed from that file so the sequence stays focused on the final
clean-rebuild outcome.

## Spec Hierarchy

| Area | Role |
| --- | --- |
| `project/PRD.md` | User value, project goals, non-goals, and product-level acceptance. |
| `project/system-architecture.md` | System structure, subsystem relationships, memory map, and cross-discipline architecture. |
| Discipline BKMs | Philosophy and implementation style for RTL, DV, SW, FPGA, DevOps, and tools. |
| Discipline specs | Concrete contracts that evolve as workshop issues are completed. |
| Issues | The ordered agile work plan that states what to change and explicitly references the governing BKMs/specs. |

## What Versus How Ownership

The workshop should keep responsibilities clear:

| Artifact | Owns |
| --- | --- |
| Issue | The bounded task, milestone value, affected areas, validation, acceptance criteria, and handoff. |
| BKM | The discipline philosophy, implementation style, required patterns, anti-patterns, and review expectations. |
| Spec | The behavioral contract, architectural reason, interface meaning, artifact contract, or user-facing requirement. |
| Source | The implementation that satisfies the issue and referenced specs. |

Issues should be explicit enough for an agent to start work, but they should
not duplicate whole BKM sections. If methodology needs to change, update the BKM
file and then reference it from the issue.

## PR Expectations

| Change Type | Spec Expectation |
| --- | --- |
| New behavior | Add or extend the relevant spec. |
| Behavior correction | Correct the spec if the previous spec was wrong or incomplete. |
| Refactor with no behavior change | Reference the spec and state that behavior is unchanged. |
| Test-only change | Reference the behavior being validated and update DV/test specs if coverage intent changes. |
| Tool/DevOps change | Update tool or DevOps specs if commands, CI, artifacts, or workflow change. |

## Wiki Root Contract

`wiki/` is the product wiki/spec root for the clean rebuild. Specs evolve with
issues rather than being completed upfront. Skeleton files are intentional;
later issues fill, refine, or validate them in the same PRs that change
behavior.

Do not create `wiki/workshop/` in the clean-rebuild target. The expected spec
tree is indexed in `wiki/README.md` and the repository layout contract is
canonical in `wiki/project/root-layout.md`.

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/project/PRD.md` | Product requirements and acceptance lens. |
| `wiki/project/system-architecture.md` | System architecture, memory map, and cross-discipline structure. |
| `wiki/project/root-layout.md` | Canonical top-level repository path contract. |
| `wiki/project/BKM-project.md` | This file: project-wide spec philosophy and ownership. |
| `wiki/issues/overview.md` | Spec ownership model across disciplines. |
| `wiki/README.md` | Scaffold index for the product wiki tree. |

## First Validation Issues

| Area | Issue | Expected Outcome |
| --- | --- | --- |
| Root layout and agent contract | 01 | `root-layout.md`, `AGENTS.md`, and scaffold directories validated. |
| Wiki seed and BKMs | 03 | Spec ownership model and discipline BKMs seeded. |
| Wiki landing and generator requirements | 08 | Product wiki landing and `wiki-creator` requirements defined. |
| Wiki presentation polish | 45 | Landing page, navigation, and spec presentation validated. |

## How Issues Should Reference This BKM

Name `wiki/project/BKM-project.md` when an issue changes project-wide spec
philosophy, ownership boundaries, or cross-discipline expectations. Also name
the concrete governed spec path being created or modified, such as
`wiki/project/system-architecture.md` or `wiki/project/PRD.md`.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Specs written once then ignored | They drift from implementation and stop helping rebuild. |
| Implementation without spec trace | Future agents cannot understand why the code exists. |
| Specs that over-prescribe early | Prevents learning during agile workshop increments. |
| Private chat as source of truth | Rebuild context disappears. |
| Creating `wiki/workshop/` | Splits planning away from the product wiki the rebuild must follow. |

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Spec reference | Issue/PR names the relevant spec paths. |
| BKM reference | Issue/PR names the relevant BKM paths. |
| Spec evolution | Spec updates match behavior changes. |
| Cross-discipline alignment | RTL, DV, SW, DevOps, FPGA, and tools do not contradict each other. |
| Version control | Specs and code land together. |
| Rebuild clarity | A future agent can understand the intent without private context. |
