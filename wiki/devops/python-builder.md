# Python Builder And Bootstrap Checks

Purpose: define the home and contract for the Python builder and its bootstrap
checks. This issue fills the first slice: a minimal host dependency check that
humans and agents can run before the full builder, simulation, software-image,
or FPGA flows exist.

Governing BKMs: `wiki/devops/BKM-gh.md`, `wiki/tools/BKM-tools.md`.
Governing skills: `.agents/skills/python-builder-ci/SKILL.md`,
`.agents/skills/python-tool-coder/SKILL.md`.

## Ownership

| Path | Role |
| --- | --- |
| `tools/build/` | Python builder project and CLI implementation (later issues). |
| `tools/ci_check/` | Bootstrap and policy checks used by CI, including the host dependency check. |
| `cfg/bin/` | Repo-local wrapper entrypoints, including `frog-build`. |
| `cfg/ci/` | CI helper inputs and hosted-check configuration. |

The bootstrap host check is intentionally independent from any build backend.
It depends only on the Python standard library so it runs on hosted CI without
installing the simulation, software, or FPGA toolchains.

## Host Dependency Check

### Command Shape

The integrated builder shape is the contract that later builder issues must
keep:

```text
frog-build -host_check -tag <tag>
```

At this bootstrap stage `frog-build` (`cfg/bin/frog-build`,
`cfg/bin/frog-build.cmd`) implements only the `-host_check` action and routes it
to `tools/ci_check/host_check.py`. The check is also runnable directly:

```text
python tools/ci_check/host_check.py -tag <tag>
```

### Flags

| Flag | Behavior |
| --- | --- |
| `-tag <tag>` | Label for the run; echoed in the report (default `local`). |
| `-json` | Emit a machine-readable JSON report for agents. |
| `-dry_run` | List the planned checks without probing the host; exits `0`. |
| `-h` / `--help` | Usage. |

### Report Fields

Each tool row reports:

| Field | Meaning |
| --- | --- |
| name | Logical tool name. |
| requirement | `now` (needed for current work and CI) or `later` (needed for full flows added by later issues). |
| path | Discovered executable path, or empty when missing. |
| version | First line of the tool's version output when available. |
| status | `ok`, `missing`, `missing (optional)`, or `outdated`. |
| remediation | Actionable install/PATH/runner guidance when not `ok`. |

### Requirement Classes

| Class | Examples | Failure Behavior |
| --- | --- | --- |
| `now` | `python` (>= 3.8), `git` | Missing or outdated fails the check (exit `1`). |
| `later` | Questa `vsim`, Quartus `quartus_sh`/`quartus_pgm`, RISC-V `*-elf-gcc` | Missing is reported with remediation but does not fail the bootstrap check. |

### Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | All required-now tools present (or `-dry_run`). |
| `1` | At least one required-now tool missing or outdated. |
| `2` | Usage error (no action, or an unsupported `frog-build` action). |

## CI Integration And Runner Policy

The host check runs on the default hosted runner (`runner:hosted`) in
`.github/workflows/ci.yml`. Hosted Linux provides the required-now tools, so the
step passes; required-later tools are reported as optional and do not fail
hosted CI. Licensed/local tool presence (Questa, Quartus, board access) is
validated only where those flows run, on `runner:self-hosted`, per
`wiki/devops/BKM-gh.md`.

A failing check prints the missing tool, its requirement class, and remediation,
and exits nonzero so CI surfaces the broken dependency instead of silently
passing.

## Validation

| Command | Expected |
| --- | --- |
| `python tools/ci_check/host_check.py -tag local` | Table report; exit `0` when required-now tools are present. |
| `python tools/ci_check/host_check.py -tag ci -json` | Valid JSON with `ok`, `host`, and `tools`. |
| `python tools/ci_check/host_check.py -dry_run` | Planned-check listing; exit `0`; no probes run. |
| Missing a required-now tool | `RESULT: FAIL` with remediation; exit `1`. |

## Traceability

- Issue: 05 - Add host dependency and wrapper bootstrap checks.
- Implementation: `tools/ci_check/host_check.py`, `cfg/bin/frog-build`,
  `cfg/bin/frog-build.cmd`, `.github/workflows/ci.yml`.
- Future: later issues extend `tools/build/` and the `frog-build` actions, and
  may move the required-tool registry into `cfg/` (e.g. `cfg/ip.yaml`).
