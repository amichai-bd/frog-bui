"""Builder-internal Quartus project materialization and execution helpers.

This module is intentionally not a user entrypoint.  ``frog_builder.py`` owns
the public actions and calls these helpers after resolving a software selector.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from tools.build import process_runner


BOARD_MANIFEST = Path("src/fpga/rv_cpu/de10_lite/build.yaml")
FLOW_SCHEMA = "frog.quartus_flow.v1"
MATERIALIZATION_SCHEMA = "frog.quartus_materialization.v1"
GENERATED_IMAGE_SCHEMA = "frog.generated_software_image.v1"
DEFAULT_SELECTOR = "fpga-demo"
GENERATED_ROOT = Path("workdir/fpga/rv_cpu/de10_lite")
FLOW_TOOLS = {
    "quartus_synth": "quartus_map",
    "quartus_full_compile": "quartus_sh",
}
FLOW_TIMEOUTS = {
    "quartus_synth": 3600,
    "quartus_full_compile": 7200,
}
_SAFE_SELECTOR_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_QSF_SOURCE_RE = re.compile(
    r"^\s*set_global_assignment\s+-name\s+SYSTEMVERILOG_FILE\s+(.+?)\s*$"
)
_SV_INCLUDE_RE = re.compile(r'^\s*`include\s+"([^"]+)"')
_FLOW_SUCCESS_PATTERN = re.compile(
    r"^\s*(?:;\s*)?Flow Status\s*(?::|;)\s*Successful\b",
    re.IGNORECASE | re.MULTILINE,
)
_TIMING_SUMMARY_PATTERN = re.compile(
    r"\b(?:TimeQuest|Quartus Prime)?\s*Timing Analyzer (?:Summary|was successful)\b",
    re.IGNORECASE,
)
_TIMING_SLACK_PATTERN = re.compile(
    r"\bWorst-case\s+(setup|hold|recovery|removal|minimum pulse width)\s+slack\s+is\s+"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))\b",
    re.IGNORECASE,
)
_TIMING_UNCONSTRAINED_PATTERN = re.compile(
    r"\bDesign is not fully constrained for (?:setup|hold) requirements\b",
    re.IGNORECASE,
)
_TIMING_FAILURE_PATTERNS = (
    (
        "timing requirements not met",
        re.compile(r"\btiming requirements not met\b", re.IGNORECASE),
    ),
    (
        "timing analyzer failed",
        re.compile(
            r"\btiming analyzer\b[^\r\n]*\b(?:failed|unsuccessful)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "negative named slack",
        re.compile(
            r"(?:^\s*|;\s*)(?:slack|worst-case\s+[a-z -]+\s+slack)\s*"
            r"(?::|=|is|;)\s*-(?:\d|\.\d)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)



class QuartusFlowError(ValueError):
    """Raised when a checked-in or generated Quartus contract is invalid."""


def _parse_scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [] if not inner else [_parse_scalar(item) for item in inner.split(",")]
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if re.fullmatch(r"-?[0-9]+", value):
        return int(value)
    return value


def _yaml_lines(text: str) -> List[Tuple[int, str]]:
    lines: List[Tuple[int, str]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw:
            raise QuartusFlowError(f"board manifest line {number} contains a tab")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append((len(raw) - len(raw.lstrip(" ")), stripped))
    return lines


def _parse_yaml_block(
    lines: List[Tuple[int, str]], index: int, indent: int
) -> Tuple[object, int]:
    is_list = lines[index][1].startswith("- ")
    value: object = [] if is_list else {}
    while index < len(lines):
        line_indent, content = lines[index]
        if line_indent < indent:
            break
        if line_indent > indent:
            raise QuartusFlowError(
                f"unexpected indentation in board manifest near '{content}'"
            )
        if is_list:
            if not content.startswith("- "):
                break
            item = content[2:].strip()
            if not item:
                raise QuartusFlowError("nested block-list items are not supported")
            assert isinstance(value, list)
            value.append(_parse_scalar(item))
            index += 1
            continue
        if content.startswith("- "):
            break
        key, separator, scalar = content.partition(":")
        if not separator or not key.strip():
            raise QuartusFlowError(f"invalid board manifest entry '{content}'")
        key = key.strip()
        assert isinstance(value, dict)
        if key in value:
            raise QuartusFlowError(f"duplicate board manifest key '{key}'")
        if scalar.strip():
            value[key] = _parse_scalar(scalar)
            index += 1
            continue
        index += 1
        if index >= len(lines) or lines[index][0] <= indent:
            value[key] = {}
            continue
        child_indent = lines[index][0]
        child, index = _parse_yaml_block(lines, index, child_indent)
        value[key] = child
    return value, index


def load_board_manifest(path: Path) -> dict:
    """Load the repository's deliberately small YAML subset without PyYAML."""
    lines = _yaml_lines(path.read_text(encoding="utf-8"))
    if not lines:
        raise QuartusFlowError(f"board manifest is empty: {path}")
    if lines[0][0] != 0:
        raise QuartusFlowError("board manifest must start at indentation zero")
    parsed, index = _parse_yaml_block(lines, 0, 0)
    if index != len(lines) or not isinstance(parsed, dict):
        raise QuartusFlowError("board manifest must contain one top-level mapping")
    return parsed


def _require_mapping(parent: dict, key: str) -> dict:
    value = parent.get(key)
    if not isinstance(value, dict):
        raise QuartusFlowError(f"board manifest '{key}' must be a mapping")
    return value


def _require_list(parent: dict, key: str) -> list:
    value = parent.get(key)
    if not isinstance(value, list) or not value:
        raise QuartusFlowError(f"board manifest '{key}' must be a non-empty list")
    return value


def _safe_relative_path(root: Path, value: str, label: str) -> Path:
    configured = Path(value)
    if configured.is_absolute():
        raise QuartusFlowError(f"{label} must be repository-relative: {value}")
    resolved = (root / configured).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise QuartusFlowError(f"{label} escapes the repository: {value}") from exc
    return resolved


def _repo_relative(repo_root: Path, path: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_board_manifest(repo_root: Path, manifest: dict) -> dict:
    expected_scalars = {
        "schema": "frog.fpga_board.v1",
        "board": "de10_lite",
        "device": "10M50DAF484C7G",
        "project": "frog_cpu_de10_lite",
        "top": "frog_cpu_de10_lite_top",
    }
    for key, expected in expected_scalars.items():
        if manifest.get(key) != expected:
            raise QuartusFlowError(
                f"board manifest '{key}' must be '{expected}'"
            )

    project_files = _require_mapping(manifest, "project_files")
    board_dir = (repo_root / BOARD_MANIFEST).parent.resolve()
    for key, suffix in (("qpf", ".qpf"), ("qsf", ".qsf"), ("sdc", ".sdc")):
        value = project_files.get(key)
        if not isinstance(value, str) or not value.endswith(suffix):
            raise QuartusFlowError(f"board manifest project_files.{key} is invalid")
        path = _safe_relative_path(board_dir, value, f"project_files.{key}")
        if not path.is_file():
            raise QuartusFlowError(f"checked-in project input is missing: {path}")

    software = _require_mapping(manifest, "software_image")
    if software.get("manifest_schema") != GENERATED_IMAGE_SCHEMA:
        raise QuartusFlowError(
            f"software_image.manifest_schema must be {GENERATED_IMAGE_SCHEMA}"
        )
    if software.get("default_selector") != DEFAULT_SELECTOR:
        raise QuartusFlowError(
            f"software_image.default_selector must be {DEFAULT_SELECTOR}"
        )
    required_memories = _require_list(software, "required_memories")
    if required_memories != ["imem", "dmem", "vga_text", "vga_font"]:
        raise QuartusFlowError(
            "software_image.required_memories must be imem, dmem, vga_text, vga_font"
        )

    generated_root = manifest.get("generated_root")
    if not isinstance(generated_root, str):
        raise QuartusFlowError("board manifest generated_root must be a path")
    generated = _safe_relative_path(repo_root, generated_root, "generated_root")
    if generated != (repo_root / GENERATED_ROOT).resolve():
        raise QuartusFlowError(f"generated_root must be {GENERATED_ROOT.as_posix()}")

    flows = _require_mapping(manifest, "flows")
    for flow, tool in FLOW_TOOLS.items():
        contract = _require_mapping(flows, flow)
        if contract.get("tool") != tool:
            raise QuartusFlowError(f"flows.{flow}.tool must be {tool}")
        if contract.get("runner") != "self-hosted":
            raise QuartusFlowError(f"flows.{flow}.runner must be self-hosted")
        if contract.get("output_subdir") != flow:
            raise QuartusFlowError(f"flows.{flow}.output_subdir must be {flow}")
        _require_list(contract, "required_outputs")
    return manifest


def _qsf_source_paths(repo_root: Path, board_dir: Path, qsf_path: Path) -> List[Path]:
    sources: List[Path] = []
    for line in qsf_path.read_text(encoding="utf-8").splitlines():
        match = _QSF_SOURCE_RE.match(line)
        if not match:
            continue
        raw = match.group(1).strip().strip("\"")
        source = (board_dir / raw).resolve()
        try:
            source.relative_to(repo_root.resolve())
        except ValueError as exc:
            raise QuartusFlowError(f"QSF source escapes the repository: {raw}") from exc
        if not source.is_file():
            raise QuartusFlowError(f"QSF source is missing: {raw}")
        sources.append(source)
    if not sources:
        raise QuartusFlowError("QSF does not declare any SYSTEMVERILOG_FILE inputs")
    complete = list(dict.fromkeys(sources))
    index = 0
    while index < len(complete):
        source = complete[index]
        index += 1
        if source.suffix.lower() not in (".sv", ".svh"):
            continue
        for line in source.read_text(encoding="utf-8").splitlines():
            match = _SV_INCLUDE_RE.match(line)
            if not match:
                continue
            included = (source.parent / match.group(1)).resolve()
            try:
                included.relative_to(repo_root.resolve())
            except ValueError as exc:
                raise QuartusFlowError(
                    f"SystemVerilog include escapes the repository: {match.group(1)}"
                ) from exc
            if not included.is_file():
                raise QuartusFlowError(
                    f"SystemVerilog include is missing: {match.group(1)}"
                )
            if included not in complete:
                complete.append(included)
    return complete


def _flow_root_for_attempt(repo_root: Path, selector: str, flow: str) -> Path:
    if flow not in FLOW_TOOLS:
        raise QuartusFlowError(
            f"unsupported Quartus flow '{flow}'; supported flows: "
            + ", ".join(sorted(FLOW_TOOLS))
        )
    if not _SAFE_SELECTOR_RE.fullmatch(selector):
        raise QuartusFlowError(f"invalid FPGA software selector '{selector}'")
    return repo_root.resolve() / GENERATED_ROOT / selector / flow


def build_plan(repo_root: Path, selector: str, flow: str) -> dict:
    attempt_flow_root = _flow_root_for_attempt(repo_root, selector, flow)
    manifest_path = repo_root / BOARD_MANIFEST
    manifest = validate_board_manifest(
        repo_root, load_board_manifest(manifest_path)
    )
    project = manifest["project"]
    flow_contract = manifest["flows"][flow]
    generated_root = _safe_relative_path(
        repo_root, manifest["generated_root"], "generated_root"
    )
    flow_root = generated_root / selector / flow_contract["output_subdir"]
    if flow_root.resolve() != attempt_flow_root:
        raise QuartusFlowError(
            f"flows.{flow}.output_subdir does not match the stable flow root"
        )
    project_root = flow_root / "project"
    board_dir = (repo_root / BOARD_MANIFEST).parent.resolve()
    project_dir = project_root / BOARD_MANIFEST.parent
    qsf_path = board_dir / manifest["project_files"]["qsf"]
    source_paths = _qsf_source_paths(repo_root, board_dir, qsf_path)
    project_inputs = [
        board_dir / manifest["project_files"][key]
        for key in ("qpf", "qsf", "sdc")
    ]
    board_manifest_path = repo_root / BOARD_MANIFEST
    source_paths = list(dict.fromkeys([*project_inputs, board_manifest_path, *source_paths]))
    outputs = {
        item: project_dir / "output_files" / item
        for item in flow_contract["required_outputs"]
    }
    staged_mifs = {
        memory: project_dir / "mif" / f"{project}.{memory}.mif"
        for memory in manifest["software_image"]["required_memories"]
    }
    tool = FLOW_TOOLS[flow]
    command = (
        [tool, project, f"--rev={project}"]
        if flow == "quartus_synth"
        else [tool, "--flow", "compile", project]
    )
    return {
        "manifest": manifest,
        "manifest_path": manifest_path,
        "flow": flow,
        "selector": selector,
        "project": project,
        "flow_root": flow_root,
        "project_root": project_root,
        "project_dir": project_dir,
        "source_paths": source_paths,
        "staged_mifs": staged_mifs,
        "outputs": outputs,
        "materialization_manifest": flow_root / "materialization.json",
        "report_json": flow_root / "reports" / f"{flow}.json",
        "report_markdown": flow_root / "reports" / f"{flow}.md",
        "log": flow_root / "reports" / f"{flow}.log",
        "tool": tool,
        "command": command,
        "timeout_seconds": FLOW_TIMEOUTS[flow],
    }


def _software_summary(report: dict) -> dict:
    return {
        "target": report.get("target"),
        "selector": report.get("selector"),
        "ok": report.get("ok", False),
        "dry_run": report.get("dry_run", False),
        "compiler": report.get("compiler", "not-run"),
        "toolchain_backend": report.get("toolchain_backend", "native"),
        "reason": report.get("reason") or report.get("error", ""),
        "artifacts": report.get("artifacts", {}),
    }


def _validate_generated_image(
    repo_root: Path,
    selector: str,
    report: dict,
    memories: List[str],
    expected_backend: str,
) -> dict:
    artifacts = report.get("artifacts")
    if not isinstance(artifacts, dict):
        raise QuartusFlowError("software image report has no artifact mapping")
    manifest_value = artifacts.get("image_manifest")
    if not isinstance(manifest_value, str):
        raise QuartusFlowError("software image report has no image_manifest artifact")
    manifest_path = _safe_relative_path(
        repo_root, manifest_value, "software image manifest"
    )
    try:
        generated = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise QuartusFlowError(
            f"generated software image manifest is unavailable or invalid: {exc}"
        ) from exc
    if generated.get("schema") != GENERATED_IMAGE_SCHEMA:
        raise QuartusFlowError(
            f"generated software image schema must be {GENERATED_IMAGE_SCHEMA}"
        )
    if generated.get("status") != "success" or generated.get("selector") != selector:
        raise QuartusFlowError(
            "generated software image status/selector does not match the request"
        )
    generated_backend = generated.get("toolchain", {}).get("backend")
    report_backend = report.get("toolchain_backend")
    if generated_backend != expected_backend or report_backend != expected_backend:
        raise QuartusFlowError(
            "generated software image toolchain backend does not match the request"
        )
    for memory in memories:
        key = f"{memory}_mif"
        value = artifacts.get(key)
        generated_record = generated.get("artifacts", {}).get(key, {})
        if not isinstance(value, str) or generated_record.get("path") != value:
            raise QuartusFlowError(f"generated software image is missing {key}")
        path = _safe_relative_path(repo_root, value, key)
        if not path.is_file():
            raise QuartusFlowError(f"generated software image artifact is missing: {value}")
        expected_hash = generated_record.get("sha256")
        if not expected_hash or _sha256(path) != expected_hash:
            raise QuartusFlowError(f"generated software image artifact is stale: {value}")
    return generated


def _materialize(
    repo_root: Path, plan: dict, software_report: dict, expected_backend: str
) -> dict:
    manifest = plan["manifest"]
    memories = manifest["software_image"]["required_memories"]
    generated_image = _validate_generated_image(
        repo_root,
        plan["selector"],
        software_report,
        memories,
        expected_backend,
    )
    project_root = plan["project_root"]
    project_dir = plan["project_dir"]
    if project_root.exists():
        shutil.rmtree(project_root)
    project_dir.mkdir(parents=True, exist_ok=True)

    copied: List[dict] = []
    for source in plan["source_paths"]:
        destination = project_root / source.resolve().relative_to(repo_root.resolve())
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied.append({
            "source": _repo_relative(repo_root, source),
            "materialized": _repo_relative(repo_root, destination),
            "sha256": _sha256(destination),
        })

    staged: Dict[str, str] = {}
    artifacts = software_report["artifacts"]
    for memory, destination in plan["staged_mifs"].items():
        source = _safe_relative_path(repo_root, artifacts[f"{memory}_mif"], memory)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        staged[memory] = _repo_relative(repo_root, destination)

    qsf = project_dir / manifest["project_files"]["qsf"]
    qsf_lines = [
        "",
        "# Builder-materialized software image inputs (Issue #32).",
        *[
            "set_global_assignment -name MIF_FILE "
            + destination.relative_to(project_dir).as_posix()
            for destination in plan["staged_mifs"].values()
        ],
        "",
    ]
    with qsf.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(qsf_lines))

    qsf_relative = _repo_relative(repo_root, qsf)
    for record in copied:
        if record["materialized"] == qsf_relative:
            record["sha256"] = _sha256(qsf)
            break
    payload = {
        "schema": MATERIALIZATION_SCHEMA,
        "flow": plan["flow"],
        "selector": plan["selector"],
        "project": plan["project"],
        "board_manifest": _repo_relative(repo_root, plan["manifest_path"]),
        "project_dir": _repo_relative(repo_root, project_dir),
        "software_image_manifest": software_report["artifacts"]["image_manifest"],
        "software_image_manifest_sha256": _sha256(
            _safe_relative_path(
                repo_root,
                software_report["artifacts"]["image_manifest"],
                "software image manifest",
            )
        ),
        "software_image": generated_image,
        "staged_mifs": staged,
        "sources": copied,
    }
    plan["materialization_manifest"].parent.mkdir(parents=True, exist_ok=True)
    plan["materialization_manifest"].write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return payload


def _run_command(command: List[str], cwd: Path, timeout: int) -> dict:
    return process_runner.run_command(command, cwd, timeout)


def _invalidate_previous_output(repo_root: Path, plan: dict) -> bool:
    """Remove stale evidence without following symlink/reparse ancestors."""
    flow_root = plan["flow_root"]
    generated_root = (repo_root.resolve() / GENERATED_ROOT)
    try:
        relative = flow_root.relative_to(generated_root)
    except ValueError as exc:
        raise QuartusFlowError(
            "Quartus output invalidation target escapes the generated root"
        ) from exc
    current = repo_root.resolve()
    for part in (*GENERATED_ROOT.parts, *relative.parts):
        current = current / part
        if current.is_symlink():
            raise QuartusFlowError(
                f"Quartus output invalidation refuses symlink ancestor: {current}"
            )
        if os.name == "nt" and current.exists():
            attributes = os.stat(
                current, follow_symlinks=False
            ).st_file_attributes
            if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise QuartusFlowError(
                    f"Quartus output invalidation refuses reparse ancestor: {current}"
                )
    if flow_root.exists():
        resolved = flow_root.resolve()
        try:
            resolved.relative_to(generated_root.resolve())
        except ValueError as exc:
            raise QuartusFlowError(
                "Quartus output invalidation target resolves outside generated root"
            ) from exc
        shutil.rmtree(flow_root)
        return True
    return False


def _timing_evidence(repo_root: Path, plan: dict, command_output: str) -> dict:
    required = plan["flow"] == "quartus_full_compile"
    evidence = {
        "required": required,
        "checked": False,
        "ok": None,
        "reports": [],
        "slacks": {},
        "warnings": [],
        "failures": [],
    }
    if not required:
        return evidence

    report_names = (
        f"{plan['project']}.sta.rpt",
        f"{plan['project']}.flow.rpt",
    )
    sources = [("Quartus command output", command_output)]
    for name in report_names:
        path = plan["outputs"].get(name)
        if path is None or not path.is_file():
            continue
        relative = _repo_relative(repo_root, path)
        evidence["reports"].append(relative)
        try:
            sources.append((
                relative,
                path.read_text(encoding="utf-8", errors="replace"),
            ))
        except OSError as exc:
            evidence["failures"].append(
                f"{relative}: unable to read timing evidence: {exc}"
            )

    evidence["checked"] = len(evidence["reports"]) == len(report_names)
    if not evidence["checked"]:
        evidence["failures"].append(
            "required timing and flow reports were not both available for inspection"
        )
    source_text = {name: text for name, text in sources}
    sta_name = _repo_relative(repo_root, plan["outputs"][report_names[0]])
    flow_name = _repo_relative(repo_root, plan["outputs"][report_names[1]])
    sta_text = source_text.get(sta_name, "")
    flow_text = source_text.get(flow_name, "")
    if evidence["checked"]:
        if not _FLOW_SUCCESS_PATTERN.search(flow_text):
            evidence["failures"].append(
                f"{flow_name}: successful flow status was not found"
            )
        if not _TIMING_SUMMARY_PATTERN.search(sta_text):
            evidence["failures"].append(
                f"{sta_name}: timing analyzer summary was not found"
            )
        slack_matches = _TIMING_SLACK_PATTERN.findall(sta_text)
        for name, value_text in slack_matches:
            key = name.lower().replace(" ", "_")
            value = float(value_text)
            evidence["slacks"][key] = min(
                value, evidence["slacks"].get(key, value)
            )
        required_slacks = {
            "setup", "hold", "recovery", "removal", "minimum_pulse_width"
        }
        missing_slacks = sorted(required_slacks - set(evidence["slacks"]))
        if missing_slacks:
            evidence["failures"].append(
                f"{sta_name}: authoritative worst-case slack values were missing: "
                + ", ".join(missing_slacks)
            )
        elif any(value < 0 for value in evidence["slacks"].values()):
            evidence["failures"].append(
                f"{sta_name}: negative worst-case timing slack"
            )
        if _TIMING_UNCONSTRAINED_PATTERN.search(sta_text):
            evidence["warnings"].append(
                f"{sta_name}: external I/O paths are not fully constrained"
            )
    for source_name, text in sources:
        for label, pattern in _TIMING_FAILURE_PATTERNS:
            if pattern.search(text):
                failure = f"{source_name}: {label}"
                if failure not in evidence["failures"]:
                    evidence["failures"].append(failure)
    evidence["ok"] = evidence["checked"] and not evidence["failures"]
    return evidence


def _report_markdown(report: dict) -> str:
    result = "PASS" if report["ok"] else "FAIL"
    lines = [
        f"# {report['target']} report",
        "",
        f"- Result: **{result}**",
        f"- Selector: `{report['selector']}`",
        f"- Runner: `{report['runner']}`",
        f"- Project: `{report['project']}`",
        f"- Generated project: `{report['project_dir']}`",
        f"- Reason: {report['reason']}",
        "",
        "## Outputs",
        "",
        "| Artifact | Path | Present |",
        "| --- | --- | --- |",
    ]
    for name, artifact in report["artifacts"].items():
        lines.append(
            f"| `{name}` | `{artifact['path']}` | "
            f"{'yes' if artifact['present'] else 'no'} |"
        )
    lines.extend([
        "",
        "## Command",
        "",
        "```text",
        " ".join(report["command"]),
        "```",
        "",
    ])
    return "\n".join(lines)


def _write_reports(repo_root: Path, plan: dict, report: dict, output: str) -> None:
    plan["report_json"].parent.mkdir(parents=True, exist_ok=True)
    plan["log"].write_text(output, encoding="utf-8")
    report["log"] = _repo_relative(repo_root, plan["log"])
    report["written"].append(report["log"])
    report["written"].append(_repo_relative(repo_root, plan["report_json"]))
    report["written"].append(_repo_relative(repo_root, plan["report_markdown"]))
    plan["report_markdown"].write_text(_report_markdown(report), encoding="utf-8")
    plan["report_json"].write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _base_report(
    repo_root: Path,
    plan: dict,
    software_report: dict,
    invalidated_previous_output: bool = False,
) -> dict:
    return {
        "schema": FLOW_SCHEMA,
        "target": plan["flow"],
        "flow": plan["flow"],
        "selector": plan["selector"],
        "project": plan["project"],
        "runner": "self-hosted",
        "dry_run": False,
        "ok": False,
        "status": "failed",
        "reason": "not run",
        "tool": plan["tool"],
        "project_dir": _repo_relative(repo_root, plan["project_dir"]),
        "materialization_manifest": _repo_relative(
            repo_root, plan["materialization_manifest"]
        ),
        "software_image": _software_summary(software_report),
        "software_toolchain": software_report.get("toolchain_backend", "native"),
        "command": list(plan["command"]),
        "timeout_seconds": plan["timeout_seconds"],
        "artifacts": {
            name: {
                "path": _repo_relative(repo_root, path),
                "present": path.is_file(),
            }
            for name, path in plan["outputs"].items()
        },
        "missing_artifacts": [],
        "returncode": None,
        "timed_out": False,
        "cleanup_ok": None,
        "output_tail": "",
        "invalidated_previous_output": invalidated_previous_output,
        "timing": {
            "required": plan["flow"] == "quartus_full_compile",
            "checked": False,
            "ok": None,
            "reports": [],
            "slacks": {},
            "warnings": [],
            "failures": [],
        },
        "written": [],
    }


def run(
    repo_root: Path,
    selector: str,
    flow: str,
    software_image_action: Callable[..., dict],
    dry_run: bool = False,
    software_toolchain: str = "native",
    tool_resolver: Callable[[str], Optional[str]] = shutil.which,
    command_runner: Callable[[List[str], Path, int], dict] = _run_command,
) -> dict:
    """Validate, materialize, and optionally execute one builder-owned flow."""
    invalidated_previous_output = False
    if not dry_run:
        try:
            flow_root = _flow_root_for_attempt(repo_root, selector, flow)
        except QuartusFlowError as exc:
            return {
                "schema": FLOW_SCHEMA,
                "target": flow,
                "flow": flow,
                "selector": selector,
                "runner": "self-hosted",
                "dry_run": False,
                "ok": False,
                "status": "failed",
                "reason": str(exc),
                "written": [],
            }
        try:
            invalidated_previous_output = _invalidate_previous_output(
                repo_root, {"flow_root": flow_root}
            )
        except (OSError, QuartusFlowError) as exc:
            return {
                "schema": FLOW_SCHEMA,
                "target": flow,
                "flow": flow,
                "selector": selector,
                "runner": "self-hosted",
                "dry_run": False,
                "ok": False,
                "status": "failed",
                "reason": f"unable to invalidate previous Quartus output: {exc}",
                "written": [],
            }

    try:
        plan = build_plan(repo_root, selector, flow)
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        return {
            "schema": FLOW_SCHEMA,
            "target": flow,
            "flow": flow,
            "selector": selector,
            "runner": "self-hosted",
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": str(exc),
            "invalidated_previous_output": invalidated_previous_output,
            "written": [],
        }

    try:
        planned_image = software_image_action(
            selector=selector,
            dry_run=True,
            toolchain_backend=software_toolchain,
        )
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        return {
            "schema": FLOW_SCHEMA,
            "target": flow,
            "flow": flow,
            "selector": selector,
            "runner": "self-hosted",
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": str(exc),
            "invalidated_previous_output": invalidated_previous_output,
            "written": [],
        }
    report = _base_report(
        repo_root,
        plan,
        planned_image,
        invalidated_previous_output=invalidated_previous_output,
    )
    report["dry_run"] = dry_run
    if not planned_image.get("ok"):
        report["reason"] = (
            "software image input contract failed: "
            + (planned_image.get("reason") or planned_image.get("error", "unknown error"))
        )
        return report

    resolved_tool = tool_resolver(plan["tool"])
    command = list(plan["command"])
    if resolved_tool:
        command[0] = resolved_tool
    report["tool"] = resolved_tool or plan["tool"]
    report["command"] = command
    if dry_run:
        report.update(
            ok=True,
            status="planned",
            reason=(
                "dry-run validated board inputs, selected software-image inputs, "
                "generated paths, and the self-hosted Quartus command"
            ),
        )
        return report
    if not resolved_tool:
        report["reason"] = (
            f"{plan['tool']} not found on PATH; install Intel Quartus and run "
            "this builder-owned FPGA action on runner:self-hosted, or use -dry_run"
        )
        return report

    built_image = software_image_action(
        selector=selector,
        dry_run=False,
        toolchain_backend=software_toolchain,
    )
    report["software_image"] = _software_summary(built_image)
    if not built_image.get("ok"):
        report["reason"] = (
            "software image build failed: "
            + (built_image.get("reason") or built_image.get("error", "unknown error"))
        )
        return report

    try:
        _materialize(repo_root, plan, built_image, software_toolchain)
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        report["reason"] = f"Quartus project materialization failed: {exc}"
        return report
    report["written"].append(
        _repo_relative(repo_root, plan["materialization_manifest"])
    )
    report["written"].extend(
        _repo_relative(repo_root, path) for path in plan["staged_mifs"].values()
    )

    result = command_runner(command, plan["project_dir"], plan["timeout_seconds"])
    output = result.get("output") or ""
    report["returncode"] = result.get("returncode")
    report["timed_out"] = bool(result.get("timed_out"))
    report["cleanup_ok"] = result.get("cleanup_ok")
    report["output_tail"] = "\n".join(output.strip().splitlines()[-30:])
    report["artifacts"] = {
        name: {
            "path": _repo_relative(repo_root, path),
            "present": path.is_file(),
        }
        for name, path in plan["outputs"].items()
    }
    report["missing_artifacts"] = [
        name for name, artifact in report["artifacts"].items()
        if not artifact["present"]
    ]
    report["timing"] = _timing_evidence(repo_root, plan, output)
    timing_ok = (
        not report["timing"]["required"] or report["timing"]["ok"] is True
    )
    report["ok"] = (
        bool(result.get("ok"))
        and not report["missing_artifacts"]
        and timing_ok
    )
    report["status"] = "success" if report["ok"] else "failed"
    if not result.get("ok"):
        report["reason"] = (
            f"{plan['tool']} timed out after {plan['timeout_seconds']} seconds"
            if result.get("timed_out") else
            f"{plan['tool']} failed with return code {result.get('returncode')}"
        )
    elif report["missing_artifacts"]:
        report["reason"] = (
            "Quartus command succeeded but required outputs are missing: "
            + ", ".join(report["missing_artifacts"])
        )
    elif report["timing"]["required"] and not report["timing"]["ok"]:
        report["reason"] = (
            "Quartus full compile produced timing-failure evidence: "
            + "; ".join(report["timing"]["failures"])
        )
    else:
        report["reason"] = "Quartus flow completed with every required output"
    _write_reports(repo_root, plan, report, output)
    return report
