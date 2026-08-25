# Agents

## Mission

`frog-bui` is the human-led FROG clean rebuild. Work through the imported
GitHub issues in numeric order. The repo starts with a wiki/spec scaffold and
live RTL contracts so a human plus AI can converge on the intended structure
without copying hidden context from another checkout.

## Canonical Layout

The root directory contract lives in `wiki/project/root-layout.md`. Reuse the
paths defined there for configuration, source, tools, wiki specs, agent skills,
and local output locations.

Top-level source areas:

```text
.
|-- .agents/
|   `-- skills/
|-- cfg/
|   |-- bin/
|   |-- ci/
|   |-- schema/
|   |-- ip.yaml
|   `-- memory_map.yaml
|-- src/
|   |-- rtl/
|   |   |-- common/
|   |   |-- rv_cpu/
|   |   |-- uart_ctrl/
|   |   `-- ps2_keyboard/
|   |-- dv/
|   |   |-- rv_cpu/
|   |   |-- uart_ctrl/
|   |   `-- ps2_keyboard/
|   |-- sw/
|   |   |-- include/frog/
|   |   |-- runtime/
|   |   `-- assets/
|   `-- fpga/
|       `-- rv_cpu/de10_lite/
|-- tools/
|   |-- build/
|   |-- ci_check/
|   |-- uart_ctrl/
|   |-- wiki_creator/
|   |-- fpga/
|   `-- stats/
|-- worktrees/        # ignored disposable Codex issue worktrees
`-- wiki/
    |-- cfg/
    |-- project/
    |-- presentations/
    |-- devops/
    |-- issues/
    |-- src/
    |   |-- rtl/MAS/
    |   |-- dv/
    |   |   |-- tb/
    |   |   `-- regression/
    |   |-- sw/platform-stack/
    |   |-- fpga/de10_lite/
    |   `-- tools/
    `-- tools/
```

Do not create `wiki/workshop/` in the clean-rebuild target.

## Agent Workflow

Before starting any issue, re-read this section and
`wiki/issues/BKM-issues.md`. The canonical issue execution workflow and
copyable checklist live in `wiki/issues/BKM-issues.md`; do not rely on memory or
chat history.

### Codex Worktree Workflow

Normal Codex agent work happens in a dedicated git worktree under the repo-root
`worktrees/` directory, not in the primary checkout. `worktrees/` is ignored
source-control scratch space for disposable task checkouts. The primary checkout
is reserved for the human, coordination, and other agents; do not mix issue work
or staged changes there.

Each worktree is assigned to exactly one issue or one approved one-off task and
uses one correlated branch:

```text
worktrees/issue-10-dv-sw-smoke/  <->  codex/issue-10-dv-sw-smoke
worktrees/issue-68-worktree-policy/  <->  codex/issue-68-worktree-policy
```

Create the worktree from the current remote base, then do all reads, edits,
validation, commits, pushes, and PR creation from inside that worktree:

```text
git fetch origin main
git worktree add -b codex/issue-<n>-<slug> worktrees/issue-<n>-<slug> origin/main
```

For one-off tasks, use an issue-backed branch and worktree name such as
`codex/issue-68-worktree-policy` and `worktrees/issue-68-worktree-policy/`.
Preserve unrelated changes in the primary checkout or other worktrees; never
stage them into the current issue PR.

After the PR merges and required issue closure evidence is present, treat the
worktree as disposable local output. Remove the child worktree and then delete
or prune the correlated branch when it is safe:

```text
git worktree remove worktrees/issue-<n>-<slug>
git branch -d codex/issue-<n>-<slug>
git fetch --prune
```

For each issue:

1. Read the issue body completely.
2. Read every referenced file under `wiki/`, the governing BKM, and the
   repo-local skill that covers the paths you will touch (see Repo-Local Skills).
3. Use the scaffold and governing specification files as contracts, not as
   permission to skip design, review, tests, or spec updates.
4. Create one focused worktree under `worktrees/` and one focused branch tied
   to the issue. Do not perform normal agent work directly in the primary
   checkout or on `main`.
5. Make one focused branch and PR for that issue from the issue worktree.
6. Update specs and implementation together when behavior changes.
7. Run the issue validation commands or document the exact blocker.
8. Open a PR that references concrete `wiki/` paths and closes the issue.
9. Before closing, comment on the issue with what went well, what was difficult,
   and how it was resolved. When the issue adds a command-driven user feature,
   also use `.agents/skills/feature-test-comment/SKILL.md` to leave a short,
   copy-paste quick-test comment; skip it for documentation-only and internal
   changes.
10. For issues labeled `ordered`, do not start the next ordered issue until the
    PR is merged, the closure comment is present, and the linked issue is closed
    with `state:closed`, unless the issue records a documented human-approved
    exception or blocker.

Issue lifecycle, labels, and PR policy are expanded in later issues. Until then,
follow `wiki/issues/BKM-issues.md` and `wiki/devops/BKM-gh.md`.

## Builder-Owned FPGA Flows

Quartus synthesis, full compile, MIF reload, programming, and statistics are
builder-owned flows exposed through the Python builder and `tools/fpga/`
wrappers. Do not create standalone Quartus-named user-entrypoint tool families
for synth, program, or stats.

## Generated Output Policy

The following are not source:

- `workdir/`
- `worktrees/`
- Python builder caches and local package/build output
- Simulator logs and waveform databases
- Generated MIF/SOF/report artifacts
- Quartus local databases and `output_files/`

Do not commit generated build outputs, simulator outputs, Quartus databases,
SOF/MIF outputs, or temporary work directories unless a later issue explicitly
changes that policy.

## Validation Ladder

Run the lowest applicable rung that exercises the change and record the exact
command and result in the PR, or document the exact blocker and the evidence
gathered instead. Do not silence or locally treat a required failure as
passing.

1. **Docs/spec** — link and path review for `wiki/`, skill, and BKM references.
2. **Tools** — tool/CLI checks, `--help`, JSON, and dry-run paths.
3. **RTL** — package and module compile or lint.
4. **DV** — simulation and the named regression level.
5. **FPGA** — builder-owned synth, compile, MIF reload, program, and stats
   (these need `runner:self-hosted`).

Hosted GitHub-hosted runners are the default; self-hosted runners are reserved
for licensed tools, hardware, or board access per `wiki/devops/BKM-gh.md`. The
runner responsibility matrix in `wiki/devops/gh-ci-and-runner.md` maps each rung
to its runner class and gating level.

## Pull Request And Review Policy

Follow `wiki/issues/BKM-issues.md` and `wiki/devops/BKM-gh.md`:

- One focused branch and one PR per issue; a PR closes exactly its issue unless
  an approved exception is documented.
- Fill `.github/pull_request_template.md`: `Closes #<issue>`, concrete `wiki/`
  paths, validation commands and results, artifact classification, and handoff.
- Move the issue through `state:open` -> `state:in-progress` -> `state:in-review`
  -> `state:closed` using exactly one `state:*` label at a time; open the PR when
  entering InReview.
- Merge requires required checks and review approval; author approval or a green
  local command is not review approval.
- After merge, add the closure comment (what went well, what was difficult, how
  it was resolved, remaining handoff). For a command-driven user feature, also
  add the concise quick-test comment required by
  `.agents/skills/feature-test-comment/SKILL.md`, then set `state:closed`.

## Important Hints

- `wiki/` is the project spec tree that the workshop issues fill and refine.
- `wiki/issues/50-issue-outline.md` and
  `wiki/issues/final-project-capabilities.md` anchor the ordered rebuild plan.
- `wiki/src/rtl/BKM-RTL.md` is the single authoritative project-wide RTL coding
  and signal-naming convention.
- `wiki/src/rtl/HAS.md` owns the high-level RTL architecture and pipeline timing
  contract; grouped files under `wiki/src/rtl/MAS/` own module-specific behavior.
- `wiki/src/rtl/MAS/module-interface-ledger.md` is the live module ownership and
  interface-status map. Use it before adding or renaming RTL modules.
- An external repository may be used as style evidence only when an issue pins
  the exact revision and files inspected. Never import its logic, architecture,
  implementation, or comments as hidden design context.

## Repo-Local Skills

Bootstrap skills live under `.agents/skills/`. Each skill names the BKM files
that govern it and instructs you to read those BKMs before editing covered
paths. Read the matching skill and its governing BKM before touching the paths
it owns, in addition to any skill an issue names explicitly:

| Skill | Read Before Touching | Governing BKMs |
| --- | --- | --- |
| `.agents/skills/python-builder-ci/SKILL.md` | `tools/build/`, `tools/ci_check/`, `cfg/ci/`, `.github/workflows/` | `wiki/devops/BKM-gh.md`, `wiki/tools/BKM-tools.md` |
| `.agents/skills/python-tool-coder/SKILL.md` | `tools/uart_ctrl/`, `tools/wiki_creator/`, `tools/stats/`, non-builder `tools/fpga/` | `wiki/tools/BKM-tools.md` |
| `.agents/skills/rtl-coder/SKILL.md` | `src/rtl/` | `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/BKM-MAS.md` |
| `.agents/skills/dv-testbench-coder/SKILL.md` | `src/dv/` | `wiki/src/dv/BKM-dv.md`, `wiki/src/dv/tb/BKM-tb.md`; also `wiki/src/rtl/BKM-RTL.md` for consumed RTL identifiers |
| `.agents/skills/sw-platform-coder/SKILL.md` | `src/sw/` | `wiki/src/sw/BKM-sw.md` |
| `.agents/skills/fpga-flow/SKILL.md` | `src/fpga/`, builder-owned `tools/fpga/` | `wiki/src/fpga/BKM-fpga.md`, `wiki/devops/BKM-gh.md`; also `wiki/src/rtl/BKM-RTL.md` for consumed RTL identifiers |
| `.agents/skills/wiki-spec-writer/SKILL.md` | `wiki/` specs | the BKM for the discipline being documented |
| `.agents/skills/feature-test-comment/SKILL.md` | Closeout of command-driven, user-testable features | `wiki/issues/BKM-issues.md`, `wiki/devops/BKM-gh.md` |

General operating rules belong in this file, not in a parallel rules tree. If a
skill, its governing BKM, and the issue disagree, update them together in the
same PR or record the conflict as a blocker on the issue before proceeding.
