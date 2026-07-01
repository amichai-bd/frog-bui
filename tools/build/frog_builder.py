#!/usr/bin/env python3
"""FROG Python builder bootstrap entrypoint.

This is the first repo-local builder slice. It keeps hosted CI behavior small:
run the existing host dependency check, verify that builder-owned config seeds
exist, and report the target taxonomy that later issues will fill in.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ci_check import host_check  # noqa: E402
from tools.wiki_creator import wiki_creator  # noqa: E402


@dataclass(frozen=True)
class Target:
    name: str
    family: str
    runner: str
    status: str
    description: str


TARGETS = [
    Target("bootstrap", "config-qa", "hosted", "implemented",
           "Hosted-safe builder bootstrap and config seed validation."),
    Target("host_check", "config-qa", "hosted", "implemented",
           "Host dependency report for required-now and required-later tools."),
    Target("config_qa", "config-qa", "hosted", "implemented",
           "Validate checked-in builder-owned configuration seeds."),
    Target("rtl_compile", "rtl-compile", "hosted", "implemented",
           "Run bootstrap RTL package and macro static checks."),
    Target("dv_compile", "dv-compile", "self-hosted-later", "planned",
           "Compile DV environments and testbench packages."),
    Target("software_image", "software-image", "hosted-later", "planned",
           "Build FROG software images from source and assets."),
    Target("software_image_sim", "software-image-sim", "self-hosted-later",
           "planned", "Run a software image in an RTL simulation test."),
    Target("regression", "regression", "self-hosted-later", "planned",
           "Run selected regression suites and collect logs."),
    Target("isa_coverage_report", "report", "hosted-later", "planned",
           "Create ISA and coverage reports from checked-in manifests/logs."),
    Target("quartus_synth", "fpga", "self-hosted-later", "planned",
           "Run Quartus synthesis through the builder."),
    Target("quartus_full_compile", "fpga", "self-hosted-later", "planned",
           "Run a full Quartus compile through the builder."),
    Target("mif_reload", "fpga", "self-hosted-later", "planned",
           "Reload generated MIF content through builder-owned FPGA flow."),
    Target("safe_program", "fpga", "self-hosted-later", "planned",
           "Program a board only through checked builder safeguards."),
    Target("stats_collection", "stats", "hosted-later", "planned",
           "Collect size, coverage, and implementation statistics."),
    Target("wiki_generation", "wiki", "hosted", "implemented",
           "Run wiki generation and consistency checks."),
]

CONFIG_REQUIREMENTS = {
    "cfg/ip.yaml": [
        "version:",
        "status:",
        "ownership:",
        "ip:",
        "ci_selectors:",
        "artifact_policy:",
    ],
    "cfg/memory_map.yaml": [
        "version:",
        "status:",
        "ownership:",
        "address_width:",
        "regions:",
        "registers:",
        "consumer_rule:",
    ],
}

RTL_STATIC_REQUIREMENTS = {
    "src/rtl/common/macros.svh": [
        "`ifndef FROG_MACROS_SVH",
        "`define DFF(",
        "`define DFF_RST(",
        "`define DFF_RST_VAL(",
        "`define DFF_EN(",
        "`define DFF_RST_EN(",
        "`define DFF_MEM(",
        "`define DFF_MEM_RST(",
        "`define FROG_ASSERT(",
        "`define FROG_ASSERT_NEVER(",
        "`define FROG_ASSERT_KNOWN(",
        "`define FROG_ASSERT_STABLE_WHEN(",
    ],
    "src/rtl/rv_cpu/rv_pkg.sv": [
        "package rv_pkg;",
        "RV_XLEN",
        "RV_RESET_PC",
        "FROG_IMEM_BASE_ADDR",
        "FROG_DMEM_BASE_ADDR",
        "FROG_MMIO_BASE_ADDR",
        "FROG_VGA_BASE_ADDR",
        "FROG_VGA_FONT_BASE_ADDR",
        "typedef enum logic",
        "t_alu_op",
        "t_alu_sel",
        "t_imm_sel",
        "t_branch_kind",
        "t_mem_access_width",
        "t_mem_cmd",
        "t_wb_sel",
        "t_pc_sel",
        "t_decode_class",
        "t_instruction_record",
        "t_if_ctrl",
        "t_ctrl",
        "t_decode_ctrl",
        "t_ctrl_Q102H",
        "t_exe_ctrl",
        "t_execute_result",
        "t_ma_ctrl",
        "t_core2mem_req",
        "t_core2mem_resp",
        "t_mmio_req",
        "t_mmio_resp",
        "t_reg_writeback",
        "t_debug_mem_req",
        "t_debug_mem_resp",
        "t_retire",
        "mmio_access_from_req",
        "mmio_merge_word",
        "mmio_read_data_from_word",
        "endpackage",
    ],
}


def _target_dict(target: Target) -> Dict[str, str]:
    return {
        "name": target.name,
        "family": target.family,
        "runner": target.runner,
        "status": target.status,
        "description": target.description,
    }


def _validate_config_file(relative_path: str, required_markers: List[str]) -> dict:
    path = REPO_ROOT / relative_path
    item = {"path": relative_path, "ok": True, "missing": []}
    if not path.exists():
        item["ok"] = False
        item["missing"] = ["file"]
        return item

    text = path.read_text(encoding="utf-8")
    missing = [marker for marker in required_markers if marker not in text]
    item["missing"] = missing
    item["ok"] = not missing
    return item


def run_config_qa() -> dict:
    checks = [
        _validate_config_file(path, markers)
        for path, markers in CONFIG_REQUIREMENTS.items()
    ]
    return {"ok": all(check["ok"] for check in checks), "checks": checks}


def _run_command(command: List[str], cwd: Path) -> dict:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=30,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "command": command,
            "returncode": None,
            "output": exc.stdout or "command timed out after 30 seconds",
            "ok": False,
            "timeout": True,
        }
    return {
        "command": command,
        "returncode": completed.returncode,
        "output": completed.stdout,
        "ok": completed.returncode == 0,
        "timeout": False,
    }


def _run_optional_rtl_simulator_compile() -> dict:
    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    if not vlib or not vlog:
        return {
            "status": "skipped",
            "reason": "vlib/vlog not found on PATH; static bootstrap check only",
            "ok": True,
        }

    build_dir = (
        Path(tempfile.gettempdir())
        / "frog-bui"
        / "rtl_compile"
        / f"run_{os.getpid()}"
    )
    build_dir.mkdir(parents=True, exist_ok=True)
    src_dir = build_dir / "src"
    src_dir.mkdir(exist_ok=True)
    pkg_path = src_dir / "rv_pkg.sv"
    macros_path = src_dir / "macros.svh"
    shutil.copy2(REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_pkg.sv", pkg_path)
    shutil.copy2(REPO_ROOT / "src" / "rtl" / "common" / "macros.svh", macros_path)
    smoke_path = build_dir / "rtl_compile_smoke.sv"
    smoke_path.write_text(
        """`include "macros.svh"

module rtl_compile_smoke
    import rv_pkg::*;
(
    input logic clk,
    input logic rst
);
    logic [RV_XLEN-1:0] q;
    logic [RV_XLEN-1:0] d;

    `DFF_RST(q, d, clk, rst)

endmodule
""",
        encoding="utf-8",
    )

    work_lib = build_dir / "work"
    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{src_dir}",
            str(pkg_path),
            str(smoke_path),
        ],
    ]
    results = [_run_command(command, REPO_ROOT) for command in commands]
    return {
        "status": "run",
        "workdir": str(build_dir),
        "commands": results,
        "ok": all(result["ok"] for result in results),
    }


def run_rtl_compile(dry_run: bool = False, run_simulator: bool = False) -> dict:
    checks = []
    for relative_path, required_markers in RTL_STATIC_REQUIREMENTS.items():
        path = REPO_ROOT / relative_path
        item = {
            "path": relative_path,
            "ok": True,
            "missing": [],
            "notes": [],
        }
        if not path.exists():
            item["ok"] = False
            item["missing"] = ["file"]
            checks.append(item)
            continue

        text = path.read_text(encoding="utf-8")
        item["missing"] = [
            marker for marker in required_markers if marker not in text
        ]
        if item["missing"]:
            item["ok"] = False
        if "wiki/workshop/" in text:
            item["ok"] = False
            item["notes"].append("forbidden wiki/workshop reference")
        checks.append(item)

    static_ok = all(check["ok"] for check in checks)
    if dry_run:
        simulator_compile = {
            "status": "planned",
            "reason": "dry-run requested",
            "ok": True,
        }
    elif run_simulator and static_ok:
        simulator_compile = _run_optional_rtl_simulator_compile()
    elif static_ok:
        simulator_compile = {
            "status": "skipped",
            "reason": "pass -simulator to run local vlib/vlog smoke compile",
            "ok": True,
        }
    else:
        simulator_compile = {
            "status": "skipped",
            "reason": "static checks failed",
            "ok": False,
        }

    return {
        "target": "rtl_compile",
        "mode": "bootstrap",
        "ok": static_ok and simulator_compile["ok"],
        "checks": checks,
        "simulator_compile": simulator_compile,
    }


def _render_config_qa_text(report: dict) -> str:
    lines = ["FROG config QA"]
    for check in report["checks"]:
        status = "ok" if check["ok"] else "FAIL"
        lines.append(f"  - {check['path']}: {status}")
        if check["missing"]:
            lines.append("    missing markers: " + ", ".join(check["missing"]))
    lines.append("RESULT: " + ("pass" if report["ok"] else "FAIL"))
    return "\n".join(lines)


def _render_rtl_compile_text(report: dict) -> str:
    lines = ["FROG RTL compile target (bootstrap mode)"]
    for check in report["checks"]:
        status = "ok" if check["ok"] else "FAIL"
        lines.append(f"  - {check['path']}: {status}")
        if check["missing"]:
            lines.append("    missing markers: " + ", ".join(check["missing"]))
        for note in check["notes"]:
            lines.append("    note: " + note)
    sim = report["simulator_compile"]
    lines.append("simulator compile: " + sim["status"])
    if sim.get("reason"):
        lines.append("  reason: " + sim["reason"])
    for command in sim.get("commands", []):
        rendered = " ".join(command["command"])
        lines.append(f"  - {rendered}: {'pass' if command['ok'] else 'FAIL'}")
        if not command["ok"] and command.get("output"):
            output_lines = command["output"].strip().splitlines()
            for output_line in output_lines[-12:]:
                lines.append("    " + output_line)
    lines.append("RESULT: " + ("pass" if report["ok"] else "FAIL"))
    return "\n".join(lines)


def _build_bootstrap_report(tag: str, dry_run: bool) -> dict:
    report = {
        "target": "bootstrap",
        "tag": tag,
        "host": {"platform": platform.platform(), "python": platform.python_version()},
        "dry_run": dry_run,
        "steps": [],
        "targets": [_target_dict(t) for t in TARGETS],
    }
    if dry_run:
        report["ok"] = True
        report["steps"] = [
            {"name": "host_check", "planned": True},
            {"name": "config_qa", "planned": True},
        ]
        return report

    host_report = host_check.collect_report(tag)
    config_report = run_config_qa()
    report["steps"] = [
        {"name": "host_check", "ok": host_report["ok"], "report": host_report},
        {"name": "config_qa", "ok": config_report["ok"], "report": config_report},
    ]
    report["ok"] = all(step["ok"] for step in report["steps"])
    return report


def _render_bootstrap_text(report: dict) -> str:
    lines = [f"FROG builder bootstrap (tag={report['tag']})"]
    lines.append(f"host: {report['host']['platform']}")
    lines.append("")
    if report["dry_run"]:
        lines.append("Planned steps:")
        for step in report["steps"]:
            lines.append(f"  - {step['name']}")
        lines.append("")
        lines.append("Dry-run performs no host probes or config validation.")
        return "\n".join(lines)

    for step in report["steps"]:
        lines.append(f"{step['name']}: {'pass' if step['ok'] else 'FAIL'}")
        if step["name"] == "config_qa":
            lines.append(_render_config_qa_text(step["report"]))
    lines.append("")
    lines.append("Implemented targets:")
    for target in report["targets"]:
        if target["status"] == "implemented":
            lines.append(f"  - {target['name']} [{target['runner']}]")
    lines.append("")
    lines.append("RESULT: " + ("pass" if report["ok"] else "FAIL"))
    return "\n".join(lines)


def _print_targets(as_json: bool) -> int:
    targets = [_target_dict(t) for t in TARGETS]
    if as_json:
        print(json.dumps({"targets": targets}, indent=2))
    else:
        for target in targets:
            print(
                f"{target['name']:<22} {target['status']:<12} "
                f"{target['runner']:<18} {target['description']}"
            )
    return 0


def _bootstrap_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="frog-build -bootstrap",
        description="Run the hosted-safe FROG builder bootstrap target.",
    )
    parser.add_argument("-tag", "--tag", default="local",
                        help="Label for this builder run (default: local).")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json",
                        help="Emit machine-readable JSON.")
    parser.add_argument("-dry_run", "--dry-run", action="store_true",
                        dest="dry_run",
                        help="List planned bootstrap steps without probing.")
    return parser


def _usage() -> str:
    return (
        "usage: frog-build <action> [flags]\n"
        "\n"
        "implemented actions:\n"
        "  -bootstrap       run hosted-safe builder bootstrap target\n"
        "  -host_check      run host dependency report\n"
        "  -config_qa       validate builder-owned config seeds\n"
        "  -rtl_compile     run bootstrap RTL package/macro static checks\n"
        "  -wiki_generation generate the static wiki site\n"
        "  -list_targets    list implemented and planned builder targets\n"
        "\n"
        "common flags: -tag <tag>, -json, -dry_run, -simulator\n"
    )


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        stream = sys.stdout if argv and argv[0] in ("-h", "--help") else sys.stderr
        stream.write(_usage())
        return 0 if argv else 2

    action = argv[0]
    rest = argv[1:]

    if action in ("-host_check", "--host-check"):
        return host_check.main(rest)

    if action in ("-bootstrap", "--bootstrap"):
        parser = _bootstrap_parser()
        args = parser.parse_args(rest)
        report = _build_bootstrap_report(args.tag, args.dry_run)
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_render_bootstrap_text(report))
        return 0 if report["ok"] else 1

    if action in ("-config_qa", "--config-qa"):
        as_json = "-json" in rest or "--json" in rest
        report = run_config_qa()
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_render_config_qa_text(report))
        return 0 if report["ok"] else 1

    if action in ("-rtl_compile", "--rtl-compile"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        run_simulator = "-simulator" in rest or "--simulator" in rest
        report = run_rtl_compile(
            dry_run=dry_run,
            run_simulator=run_simulator,
        )
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_render_rtl_compile_text(report))
        return 0 if report["ok"] else 1

    if action in ("-wiki_generation", "--wiki-generation"):
        return wiki_creator.main(rest)

    if action in ("-list_targets", "--list-targets"):
        return _print_targets("-json" in rest or "--json" in rest)

    sys.stderr.write(f"frog-build: action '{action}' is not implemented.\n")
    sys.stderr.write("frog-build: run 'frog-build --help' for implemented actions.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
