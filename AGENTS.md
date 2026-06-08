# AGENTS.md

## Mission

`frog-bui` is the human-led FROG clean rebuild. Work through the imported
GitHub issues in numeric order. The repo starts with a wiki/spec scaffold and
RTL reference hints so a human plus AI can converge on the intended structure
without copying hidden context from another checkout.

## Working Rule

For each issue:

1. Read the issue body completely.
2. Read every referenced file under `wiki/`.
3. Use the scaffold and hint files as contracts, not as permission to skip
   design, review, tests, or spec updates.
4. Make one focused branch and PR for that issue.
5. Update specs and implementation together when behavior changes.
6. Run the issue validation commands or document the exact blocker.
7. Before closing, comment on the issue with what went well, what was difficult,
   and how it was resolved.

## Important Hints

- `wiki/` is the project spec tree that the workshop issues fill and refine.
- `wiki/src/rtl/reference/rv-pkg-reference.md` is the strongest hint for the
  shared CPU package and should guide issues #9 and #11.
- `wiki/src/rtl/reference/module-interface-map.md` lists mature FROG module
  interfaces. Use it to define HAS/MAS/module contracts before implementing
  RTL modules.
- `wiki/src/rtl/reference/sequential-macros-reference.md` shows the expected
  RTL flop/assertion macro vocabulary.
- `wiki/src/rtl/reference/uart-ctrl-pkg-reference.md` anchors the UART debug
  protocol package for the UART/debug issues.

Do not commit generated build outputs, simulator outputs, Quartus databases,
SOF/MIF outputs, or temporary work directories unless a later issue explicitly
changes that policy.
