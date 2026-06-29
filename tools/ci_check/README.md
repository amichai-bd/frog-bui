# ci_check

Ownership: Bootstrap and policy checks used by CI.

- `host_check.py` - host dependency bootstrap check. Run via
  `python tools/ci_check/host_check.py -tag <tag>` or
  `frog-build -host_check -tag <tag>`. Contract:
  `wiki/devops/python-builder.md`.

Further policy checks are filled by later workshop issues. See
`wiki/project/root-layout.md`.
