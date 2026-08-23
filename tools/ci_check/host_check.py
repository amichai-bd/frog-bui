#!/usr/bin/env python3
"""FROG host dependency bootstrap check.

Reports which required host tools are present so humans and agents can see the
state of the host before the full Python builder, simulation, software-image,
or FPGA flows exist. This check is intentionally independent from any build
backend and depends only on the Python standard library.

Command shape (see wiki/devops/python-builder.md):

    frog-build -host_check -tag <tag>          # integrated builder shape
    python tools/ci_check/host_check.py -tag <tag>   # direct bootstrap shape

Report fields per tool: name, requirement (now/later), discovered path,
version (if available), status, and remediation.

Exit codes:
    0  all required-now tools are present
    1  at least one required-now tool is missing
    2  usage error
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys

MIN_PYTHON = (3, 8)
VERSION_PROBE_TIMEOUT_S = 5

# Requirement classes:
#   "now"   -> needed for current repo work and CI bootstrap; missing => failure
#   "later" -> needed for full simulation/software/FPGA flows added by later
#              issues; missing => reported but not a bootstrap failure.
TOOLS = [
    {
        "name": "git",
        "requirement": "now",
        "candidates": ["git"],
        "version_arg": ["--version"],
        "purpose": "Version control and CI checkout.",
        "remediation": "Install Git and ensure 'git' is on PATH "
        "(https://git-scm.com/downloads).",
    },
    {
        "name": "questa-sim",
        "requirement": "later",
        "candidates": ["vsim", "vlog"],
        "version_arg": ["-version"],
        "purpose": "RTL/DV simulation (added by later DV issues).",
        "remediation": "Install Questa/ModelSim and expose 'vsim' on PATH, or "
        "run simulation on a runner:self-hosted machine.",
    },
    {
        "name": "quartus",
        "requirement": "later",
        "candidates": ["quartus_sh"],
        "version_arg": ["--version"],
        "purpose": "Builder-owned FPGA synthesis and full compile on "
        "self-hosted runners.",
        "remediation": "Install Intel Quartus and expose 'quartus_sh' on PATH, "
        "or run FPGA flows on a runner:self-hosted machine.",
    },
    {
        "name": "quartus-programmer",
        "requirement": "later",
        "candidates": ["quartus_pgm"],
        "version_arg": ["--version"],
        "purpose": "FPGA programming (owned by the later safe-programming issue).",
        "remediation": "Install the Quartus Programmer and expose 'quartus_pgm' "
        "on PATH, or program from a runner:self-hosted machine with board access.",
    },
    {
        "name": "riscv-gcc",
        "requirement": "later",
        "candidates": [
            "riscv64-unknown-elf-gcc",
            "riscv32-unknown-elf-gcc",
        ],
        "version_arg": ["--version"],
        "purpose": "Software toolchain for FROG programs (added by later SW issues).",
        "remediation": "Install a RISC-V bare-metal GCC toolchain and expose its "
        "'*-elf-gcc' on PATH.",
    },
]


def _probe_version(path, version_arg):
    """Best-effort first line of the tool's version output."""
    try:
        result = subprocess.run(
            [path, *version_arg],
            capture_output=True,
            text=True,
            timeout=VERSION_PROBE_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    for stream in (result.stdout, result.stderr):
        if stream:
            for line in stream.splitlines():
                line = line.strip()
                if line:
                    return line
    return None


def _check_python():
    ok = sys.version_info >= MIN_PYTHON
    return {
        "name": "python",
        "requirement": "now",
        "purpose": "Runs the Python builder, CI checks, and host wrappers.",
        "path": sys.executable,
        "version": platform.python_version(),
        "status": "ok" if ok else "outdated",
        "remediation": ""
        if ok
        else f"Install Python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}.",
    }


def _check_tool(tool):
    path = None
    for candidate in tool["candidates"]:
        found = shutil.which(candidate)
        if found:
            path = found
            break
    if path is None:
        status = "missing" if tool["requirement"] == "now" else "missing (optional)"
        version = None
    else:
        status = "ok"
        version = _probe_version(path, tool["version_arg"])
    return {
        "name": tool["name"],
        "requirement": tool["requirement"],
        "purpose": tool["purpose"],
        "path": path,
        "version": version,
        "status": status,
        "remediation": "" if path else tool["remediation"],
    }


def collect_report(tag):
    tools = [_check_python()] + [_check_tool(t) for t in TOOLS]
    failures = [
        t for t in tools if t["requirement"] == "now" and t["status"] != "ok"
    ]
    return {
        "tag": tag,
        "host": {
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "ok": not failures,
        "tools": tools,
    }


def _planned_checks():
    plan = [
        {
            "name": "python",
            "requirement": "now",
            "probe": "interpreter version >= "
            f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
        }
    ]
    for tool in TOOLS:
        plan.append(
            {
                "name": tool["name"],
                "requirement": tool["requirement"],
                "probe": "PATH lookup of "
                + "/".join(tool["candidates"])
                + " then "
                + " ".join(["<tool>", *tool["version_arg"]]),
            }
        )
    return plan


def _human_summary(state, target, next_action, artifact="NOT_APPLICABLE"):
    outcomes = {
        "PASS": "completed successfully",
        "FAIL": "failed",
        "PLANNED": "planned only; nothing was executed",
    }
    return [
        f"FROG host check: {outcomes[state]}",
        f"RESULT: {state}",
        f"TARGET: host_check / tag={target}",
        "HARDWARE: NOT_APPLICABLE (no board access for this action)",
        f"ARTIFACT: {artifact}",
        f"NEXT: {next_action}",
        "DETAILS: NOT_APPLICABLE",
    ]


def _render_text(report):
    lines = []
    lines.append(f"FROG host check (tag={report['tag']})")
    lines.append(f"host: {report['host']['platform']}")
    lines.append("")
    header = f"{'TOOL':<20}{'REQUIRED':<10}{'STATUS':<18}VERSION / PATH"
    lines.append(header)
    lines.append("-" * len(header))
    for t in report["tools"]:
        detail = t.get("version") or t.get("path") or ""
        lines.append(
            f"{t['name']:<20}{t['requirement']:<10}{t['status']:<18}{detail}"
        )
    missing = [t for t in report["tools"] if t["status"].startswith("missing")
               or t["status"] == "outdated"]
    if missing:
        lines.append("")
        lines.append("Remediation:")
        for t in missing:
            lines.append(f"  - {t['name']}: {t['remediation']}")
    lines.append("")
    state = "PASS" if report["ok"] else "FAIL"
    next_action = (
        "No action required."
        if report["ok"]
        else "Install the required tools listed below, then rerun this target."
    )
    if not report["ok"]:
        lines.append("One or more required-now tools are missing.")
    return "\n".join(
        _human_summary(state, report["tag"], next_action)
        + ["", "Technical details:"]
        + lines
    )


def _render_dry_run(tag, as_json):
    plan = _planned_checks()
    if as_json:
        return json.dumps({"tag": tag, "dry_run": True, "planned": plan}, indent=2)
    lines = [f"FROG host check dry-run (tag={tag})", "Planned checks:"]
    for item in plan:
        lines.append(f"  - {item['name']} [{item['requirement']}]: {item['probe']}")
    lines.append("")
    lines.append("Dry-run performs no PATH lookups or version probes.")
    return "\n".join(
        _human_summary(
            "PLANNED", tag,
            "Run again without -dry_run to perform the planned checks.",
        )
        + ["", "Technical details:"] + lines
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="frog-build -host_check",
        description="Report presence of required FROG host tools.",
        add_help=True,
    )
    # Accept the integrated builder action flag as a harmless no-op so both
    # `frog-build -host_check -tag x` and the direct form work.
    parser.add_argument("-host_check", "--host-check", action="store_true",
                        dest="host_check", help=argparse.SUPPRESS)
    parser.add_argument("-tag", "--tag", default="local",
                        help="Label for this check run (default: local).")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json",
                        help="Emit machine-readable JSON.")
    parser.add_argument("-dry_run", "--dry-run", action="store_true",
                        dest="dry_run",
                        help="List planned checks without probing the host.")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.dry_run:
        print(_render_dry_run(args.tag, args.as_json))
        return 0

    report = collect_report(args.tag)
    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        print(_render_text(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
