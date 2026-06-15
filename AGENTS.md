# AGENTS.md

## Mission

`frog-bui` is the human-led FROG clean rebuild. Work through the imported
GitHub issues in numeric order. The repo starts with a wiki/spec scaffold and
RTL reference hints so a human plus AI can converge on the intended structure
without copying hidden context from another checkout.

## Canonical Layout

The root directory contract lives in `wiki/project/root-layout.md`. Reuse the
paths defined there for configuration, source, tools, wiki specs, agent skills,
and local output locations.

Top-level source areas:

- `cfg/bin/`, `cfg/ci/`, `cfg/ip.yaml`, `cfg/memory_map.yaml`
- `.agents/skills/`
- `src/rtl/common/`, `src/rtl/rv_cpu/`, `src/rtl/uart_ctrl/`, `src/rtl/ps2_keyboard/`
- `src/dv/rv_cpu/`, `src/dv/uart_ctrl/`, `src/dv/ps2_keyboard/`
- `src/sw/include/frog/`, `src/sw/runtime/`, `src/sw/assets/`
- `src/fpga/rv_cpu/de10_lite/`
- `tools/build/`, `tools/ci_check/`, `tools/uart_ctrl/`, `tools/wiki_creator/`,
  `tools/fpga/`, `tools/stats/`
- `wiki/project/`, `wiki/devops/`, `wiki/issues/`, `wiki/src/rtl/MAS/`,
  `wiki/src/dv/tb/`, `wiki/src/dv/regression/`, `wiki/src/sw/platform-stack/`,
  `wiki/src/fpga/de10_lite/`, `wiki/tools/`

Do not create `wiki/workshop/` in the clean-rebuild target.

## Agent Workflow

For each issue:

1. Read the issue body completely.
2. Read every referenced file under `wiki/`.
3. Use the scaffold and hint files as contracts, not as permission to skip
   design, review, tests, or spec updates.
4. Work in an assigned `worktrees/agent<n>/` checkout on a focused branch tied
   to the issue. Do not perform normal agent work directly on the primary
   checkout or on `main`.
5. Make one focused branch and PR for that issue.
6. Update specs and implementation together when behavior changes.
7. Run the issue validation commands or document the exact blocker.
8. Open a PR that references concrete `wiki/` paths and closes the issue.
9. Before closing, comment on the issue with what went well, what was difficult,
   and how it was resolved.

Issue lifecycle, labels, and PR policy are expanded in later issues. Until then,
follow `wiki/issues/BKM-issues.md` and `wiki/devops/BKM-gh.md`.

## Builder-Owned FPGA Flows

Quartus synthesis, full compile, MIF reload, programming, and statistics are
builder-owned flows exposed through the Python builder and `tools/fpga/`
wrappers. Do not create standalone Quartus-named user-entrypoint tool families
for synth, program, or stats.

## Generated Output Policy

The following are not source:

- `worktrees/` and `workdir/`
- Python builder caches and local package/build output
- Simulator logs and waveform databases
- Generated MIF/SOF/report artifacts
- Quartus local databases and `output_files/`

Do not commit generated build outputs, simulator outputs, Quartus databases,
SOF/MIF outputs, or temporary work directories unless a later issue explicitly
changes that policy.

## Important Hints

- `wiki/` is the project spec tree that the workshop issues fill and refine.
- `wiki/issues/50-issue-outline.md` and
  `wiki/issues/final-project-capabilities.md` anchor the ordered rebuild plan.
- `wiki/src/rtl/reference/rv-pkg-reference.md` is the strongest hint for the
  shared CPU package and should guide issues #9 and #11.
- `wiki/src/rtl/reference/module-interface-map.md` lists mature FROG module
  interfaces. Use it to define HAS/MAS/module contracts before implementing
  RTL modules.
- `wiki/src/rtl/reference/sequential-macros-reference.md` shows the expected
  RTL flop/assertion macro vocabulary.
- `wiki/src/rtl/reference/uart-ctrl-pkg-reference.md` anchors the UART debug
  protocol package for the UART/debug issues.

## Repo-Local Skills

Bootstrap skills live under `.agents/skills/`. Use them when an issue names them
explicitly:

- `.agents/skills/wiki-spec-writer/SKILL.md`
- `.agents/skills/python-builder-ci/SKILL.md`
