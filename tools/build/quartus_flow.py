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

from tools.build import memory_map, process_runner


BOARD_MANIFEST = Path("src/fpga/rv_cpu/de10_lite/build.yaml")
FLOW_SCHEMA = "frog.quartus_flow.v1"
MATERIALIZATION_SCHEMA = "frog.quartus_materialization.v1"
RELOAD_MATERIALIZATION_SCHEMA = "frog.mif_reload_materialization.v1"
GENERATED_IMAGE_SCHEMA = "frog.generated_software_image.v1"
DEFAULT_SELECTOR = "frog-welcome"
GENERATED_ROOT = Path("workdir/fpga/rv_cpu/de10_lite")
FLOW_TOOLS = {
    "quartus_synth": "quartus_map",
    "quartus_full_compile": "quartus_sh",
}
RELOAD_FLOW = "mif_reload"
PROGRAM_FLOW = "safe_program"
RELOAD_TOOLS = {
    "database": "quartus_cdb",
    "assembler": "quartus_asm",
}
FLOW_TIMEOUTS = {
    "quartus_synth": 3600,
    "quartus_full_compile": 7200,
}
RELOAD_TIMEOUTS = {
    "database": 900,
    "assembler": 900,
}
_SAFE_SELECTOR_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_QSF_SOURCE_RE = re.compile(
    r"^\s*set_global_assignment\s+-name\s+SYSTEMVERILOG_FILE\s+(.+?)\s*$"
)
_SV_INCLUDE_RE = re.compile(r'^\s*`include\s+"([^"]+)"')
_MIF_HEADER_RE = re.compile(r"^\s*(WIDTH|DEPTH)\s*=\s*(\d+)\s*;\s*$", re.IGNORECASE)
_MIF_ENTRY_RE = re.compile(
    r"^\s*(\[[0-9A-Fa-f]+\.\.[0-9A-Fa-f]+\]|[0-9A-Fa-f]+)"
    r"\s*:\s*([0-9A-Fa-f]+)\s*;\s*$"
)
_ASSEMBLER_STATUS_RE = re.compile(
    r";\s*Assembler Status\s*;\s*Successful\b", re.IGNORECASE
)
_ASSEMBLER_SUCCESS_RE = re.compile(
    r"Quartus Prime Assembler was successful\.\s*0 errors\b", re.IGNORECASE
)
_QUARTUS_ERROR_RE = re.compile(r"^\s*Error\s*\(", re.IGNORECASE | re.MULTILINE)
MIN_RELOAD_SOF_BYTES = 1024
_PROCESSED_MIF_RE = re.compile(
    r"^\s*Info\s*\(39025\):\s*Processed Memory Initialization File\s+(.+?)\s*$",
    re.IGNORECASE,
)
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
    try:
        model = memory_map.load_repo_model(repo_root)
    except memory_map.MemoryMapError as exc:
        raise QuartusFlowError(
            f"canonical memory-map failure at {exc.yaml_key}: {exc.message}"
        ) from exc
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
    expected_memories = [region.name for region in model.image_regions()]
    if required_memories != expected_memories:
        raise QuartusFlowError(
            "software_image.required_memories must match canonical image regions: "
            + ", ".join(expected_memories)
        )
    clock_contract = _require_mapping(manifest, "clock_contract")
    expected_pixel_hz = model.registers["vga"]["timing"]["pixel_clock_hz"]
    if clock_contract.get("pixel_hz") != expected_pixel_hz:
        raise QuartusFlowError(
            "clock_contract.pixel_hz must match "
            "registers.vga.timing.pixel_clock_hz in cfg/memory_map.yaml"
        )
    bindings = _require_mapping(software, "init_bindings")
    for memory in required_memories:
        binding = _require_mapping(bindings, memory)
        source_value = binding.get("source")
        primitive = binding.get("primitive")
        init_file = binding.get("init_file")
        if not isinstance(source_value, str):
            raise QuartusFlowError(
                f"software_image.init_bindings.{memory}.source is invalid"
            )
        source = _safe_relative_path(
            repo_root, source_value, f"software_image.init_bindings.{memory}.source"
        )
        if not source.is_file():
            raise QuartusFlowError(f"memory binding source is missing: {source_value}")
        expected_init = f"mif/{manifest['project']}.{memory}.mif"
        if init_file != expected_init:
            raise QuartusFlowError(
                f"software_image.init_bindings.{memory}.init_file must be {expected_init}"
            )
        source_text = source.read_text(encoding="utf-8")
        if not isinstance(primitive, str) or primitive not in source_text:
            raise QuartusFlowError(
                f"memory binding source does not instantiate {primitive!r}: {source_value}"
            )
        lane_init_files = binding.get("lane_init_files")
        if memory.startswith("vga_"):
            expected_lanes = [
                f"mif/{manifest['project']}.{memory}.lane{lane}.mif"
                for lane in range(4)
            ]
            if lane_init_files != expected_lanes:
                raise QuartusFlowError(
                    f"software_image.init_bindings.{memory}.lane_init_files must name four byte lanes"
                )
            markers = [
                f'.INIT_FILE_{lane}  ("{path}")'
                for lane, path in enumerate(expected_lanes)
            ]
        else:
            if lane_init_files is not None:
                raise QuartusFlowError(
                    f"software_image.init_bindings.{memory}.lane_init_files is not allowed"
                )
            markers = [f'.INIT_FILE  ("{init_file}")']
        ram_summary_hierarchies = binding.get("ram_summary_hierarchies")
        if (
            not isinstance(ram_summary_hierarchies, list)
            or len(ram_summary_hierarchies) != len(markers)
            or any(
                not isinstance(hierarchy, str) or not hierarchy.strip()
                for hierarchy in ram_summary_hierarchies
            )
        ):
            raise QuartusFlowError(
                f"software_image.init_bindings.{memory}.ram_summary_hierarchies "
                "must name one non-empty hierarchy per bound MIF"
            )
        if any(marker not in source_text for marker in markers):
            raise QuartusFlowError(
                f"memory binding source does not bind every {memory} RAM lane: {source_value}"
            )

    qsf = _safe_relative_path(
        (repo_root / BOARD_MANIFEST).parent,
        manifest["project_files"]["qsf"],
        "project_files.qsf",
    )
    if 'set_global_assignment -name INTERNAL_FLASH_UPDATE_MODE "SINGLE IMAGE WITH ERAM"' not in qsf.read_text(encoding="utf-8"):
        raise QuartusFlowError(
            "QSF must select SINGLE IMAGE WITH ERAM for initialized MAX 10 RAM"
        )

    generated_root = manifest.get("generated_root")
    if not isinstance(generated_root, str):
        raise QuartusFlowError("board manifest generated_root must be a path")
    generated = _safe_relative_path(repo_root, generated_root, "generated_root")
    if generated != (repo_root / GENERATED_ROOT).resolve():
        raise QuartusFlowError(f"generated_root must be {GENERATED_ROOT.as_posix()}")

    flows = _require_mapping(manifest, "flows")
    expected_outputs = {
        "quartus_synth": [f"{manifest['project']}.map.rpt"],
        "quartus_full_compile": [
            f"{manifest['project']}.map.rpt",
            f"{manifest['project']}.fit.rpt",
            f"{manifest['project']}.sta.rpt",
            f"{manifest['project']}.flow.rpt",
            f"{manifest['project']}.sof",
        ],
    }
    for flow, tool in FLOW_TOOLS.items():
        contract = _require_mapping(flows, flow)
        if contract.get("tool") != tool:
            raise QuartusFlowError(f"flows.{flow}.tool must be {tool}")
        if contract.get("runner") != "self-hosted":
            raise QuartusFlowError(f"flows.{flow}.runner must be self-hosted")
        if contract.get("output_subdir") != flow:
            raise QuartusFlowError(f"flows.{flow}.output_subdir must be {flow}")
        if _require_list(contract, "required_outputs") != expected_outputs[flow]:
            raise QuartusFlowError(
                f"flows.{flow}.required_outputs must be the canonical project artifact set: "
                + ", ".join(expected_outputs[flow])
            )
    reload_contract = _require_mapping(flows, RELOAD_FLOW)
    if reload_contract.get("tool") != RELOAD_TOOLS["database"]:
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.tool must be {RELOAD_TOOLS['database']}"
        )
    if reload_contract.get("assembler") != RELOAD_TOOLS["assembler"]:
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.assembler must be {RELOAD_TOOLS['assembler']}"
        )
    if reload_contract.get("base_flow") != "quartus_full_compile":
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.base_flow must be quartus_full_compile"
        )
    if reload_contract.get("runner") != "self-hosted":
        raise QuartusFlowError(f"flows.{RELOAD_FLOW}.runner must be self-hosted")
    if reload_contract.get("output_subdir") != RELOAD_FLOW:
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.output_subdir must be {RELOAD_FLOW}"
        )
    expected_reload_outputs = [
        f"{manifest['project']}.asm.rpt", f"{manifest['project']}.sof"
    ]
    if _require_list(reload_contract, "required_outputs") != expected_reload_outputs:
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.required_outputs must be the canonical reload artifact set: "
            + ", ".join(expected_reload_outputs)
        )
    program_contract = _require_mapping(flows, PROGRAM_FLOW)
    if program_contract.get("tool") != "quartus_pgm":
        raise QuartusFlowError(
            f"flows.{PROGRAM_FLOW}.tool must be quartus_pgm"
        )
    if program_contract.get("runner") != "self-hosted":
        raise QuartusFlowError(
            f"flows.{PROGRAM_FLOW}.runner must be self-hosted"
        )
    if program_contract.get("output_subdir") != PROGRAM_FLOW:
        raise QuartusFlowError(
            f"flows.{PROGRAM_FLOW}.output_subdir must be {PROGRAM_FLOW}"
        )
    if _require_list(program_contract, "artifact_flows") != [
        RELOAD_FLOW, "quartus_full_compile"
    ]:
        raise QuartusFlowError(
            f"flows.{PROGRAM_FLOW}.artifact_flows must prefer mif_reload then "
            "quartus_full_compile"
        )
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
    supported = {*FLOW_TOOLS, RELOAD_FLOW, PROGRAM_FLOW}
    if flow not in supported:
        raise QuartusFlowError(
            f"unsupported Quartus flow '{flow}'; supported flows: "
            + ", ".join(sorted(supported))
        )
    if not _SAFE_SELECTOR_RE.fullmatch(selector):
        raise QuartusFlowError(f"invalid FPGA software selector '{selector}'")
    return repo_root.resolve() / GENERATED_ROOT / selector / flow


def build_plan(repo_root: Path, selector: str, flow: str) -> dict:
    if flow not in FLOW_TOOLS:
        raise QuartusFlowError(
            f"flow '{flow}' is not a synthesis/full-compile materialization flow"
        )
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
    adc_ip = manifest.get("adc_ip")
    if adc_ip is not None:
        if adc_ip != {
            "source": "frog_joystick_adc.qsys", "output": "frog_joystick_adc",
            "qip": "frog_joystick_adc/synthesis/frog_joystick_adc.qip",
            "tool": "qsys-generate", "quartus_version": "25.1",
        }:
            raise QuartusFlowError("adc_ip must match the DE10-Lite modular ADC contract")
        adc_source = _safe_relative_path(board_dir, adc_ip["source"], "adc_ip.source")
        if not adc_source.is_file():
            raise QuartusFlowError("ADC Qsys source is missing")
        source_paths.append(adc_source)
    outputs = {
        item: project_dir / "output_files" / item
        for item in flow_contract["required_outputs"]
    }
    staged_mifs = {
        memory: project_dir / "mif" / f"{project}.{memory}.mif"
        for memory in manifest["software_image"]["required_memories"]
    }
    bound_mifs = {}
    for memory, binding in manifest["software_image"]["init_bindings"].items():
        values = binding.get("lane_init_files") or [binding["init_file"]]
        bound_mifs[memory] = [project_dir / Path(value) for value in values]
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
        "bound_mifs": bound_mifs,
        "outputs": outputs,
        "materialization_manifest": flow_root / "materialization.json",
        "report_json": flow_root / "reports" / f"{flow}.json",
        "report_markdown": flow_root / "reports" / f"{flow}.md",
        "log": flow_root / "reports" / f"{flow}.log",
        "tool": tool,
        "command": command,
        "timeout_seconds": FLOW_TIMEOUTS[flow],
    }


def build_reload_plan(
    repo_root: Path, selector: str, base_selector: Optional[str] = None
) -> dict:
    """Build a stable MIF-reload plan with an explicit fitted-design base."""
    base_selector = base_selector or selector
    flow_root = _flow_root_for_attempt(repo_root, selector, RELOAD_FLOW)
    manifest_path = repo_root / BOARD_MANIFEST
    manifest = validate_board_manifest(
        repo_root, load_board_manifest(manifest_path)
    )
    contract = manifest["flows"][RELOAD_FLOW]
    generated_root = _safe_relative_path(
        repo_root, manifest["generated_root"], "generated_root"
    )
    configured_root = generated_root / selector / contract["output_subdir"]
    if configured_root.resolve() != flow_root:
        raise QuartusFlowError(
            f"flows.{RELOAD_FLOW}.output_subdir does not match the stable flow root"
        )
    project = manifest["project"]
    project_root = flow_root / "project"
    project_dir = project_root / BOARD_MANIFEST.parent
    outputs = {
        item: project_dir / "output_files" / item
        for item in contract["required_outputs"]
    }
    staged_mifs = {
        memory: project_dir / "mif" / f"{project}.{memory}.mif"
        for memory in manifest["software_image"]["required_memories"]
    }
    bound_mifs = {}
    for memory, binding in manifest["software_image"]["init_bindings"].items():
        values = binding.get("lane_init_files") or [binding["init_file"]]
        bound_mifs[memory] = [project_dir / Path(value) for value in values]
    base_plan = build_plan(repo_root, base_selector, contract["base_flow"])
    commands = {
        "database": [
            RELOAD_TOOLS["database"], project, "--update_mif", f"--rev={project}",
        ],
        "assembler": [
            RELOAD_TOOLS["assembler"], project, f"--rev={project}",
        ],
    }
    return {
        "manifest": manifest,
        "manifest_path": manifest_path,
        "flow": RELOAD_FLOW,
        "selector": selector,
        "base_selector": base_selector,
        "project": project,
        "flow_root": flow_root,
        "project_root": project_root,
        "project_dir": project_dir,
        "staged_mifs": staged_mifs,
        "bound_mifs": bound_mifs,
        "outputs": outputs,
        "materialization_manifest": flow_root / "materialization.json",
        "report_json": flow_root / "reports" / f"{RELOAD_FLOW}.json",
        "report_markdown": flow_root / "reports" / f"{RELOAD_FLOW}.md",
        "log": flow_root / "reports" / f"{RELOAD_FLOW}.log",
        "tools": dict(RELOAD_TOOLS),
        "commands": commands,
        "timeouts": dict(RELOAD_TIMEOUTS),
        "base_plan": base_plan,
        "base_report": base_plan["report_json"],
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
    try:
        memory_map.validate_generated_manifest(
            generated,
            memory_map.load_repo_model(repo_root),
            source=manifest_value,
        )
    except memory_map.MemoryMapError as exc:
        raise QuartusFlowError(
            f"generated image memory-map failure at {exc.yaml_key}: {exc.message}"
        ) from exc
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


def _split_word_mif_into_byte_lanes(source: Path) -> List[str]:
    """Split the builder's deterministic little-endian WIDTH=32 MIF by byte lane."""
    text = source.read_text(encoding="utf-8")
    headers: Dict[str, int] = {}
    entries: List[Tuple[str, int]] = []
    in_content = False
    saw_end = False
    for line in text.splitlines():
        header = _MIF_HEADER_RE.match(line)
        if header and not in_content:
            headers[header.group(1).upper()] = int(header.group(2))
            continue
        if line.strip().upper() == "CONTENT BEGIN":
            if in_content:
                raise QuartusFlowError(f"duplicate MIF content block: {source}")
            in_content = True
            continue
        if line.strip().upper() == "END;":
            saw_end = True
            in_content = False
            continue
        if not in_content or not line.strip():
            continue
        match = _MIF_ENTRY_RE.match(line)
        if not match:
            raise QuartusFlowError(f"unsupported MIF content entry: {line.strip()}")
        value = int(match.group(2), 16)
        if value > 0xFFFFFFFF:
            raise QuartusFlowError(f"MIF data exceeds WIDTH=32: {source}")
        entries.append((match.group(1).upper(), value))
    if headers.get("WIDTH") != 32 or not headers.get("DEPTH") or not saw_end:
        raise QuartusFlowError(f"VGA source MIF is not a complete WIDTH=32 image: {source}")
    depth = headers["DEPTH"]
    lane_texts = []
    for lane in range(4):
        lines = [
            "WIDTH=8;",
            f"DEPTH={depth};",
            "ADDRESS_RADIX=HEX;",
            "DATA_RADIX=HEX;",
            "CONTENT BEGIN",
        ]
        lines.extend(
            f"    {address} : {(value >> (8 * lane)) & 0xFF:02X};"
            for address, value in entries
        )
        lines.extend(["END;", ""])
        lane_texts.append("\n".join(lines))
    return lane_texts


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

    bound: Dict[str, List[dict]] = {}
    for memory, destinations in plan["bound_mifs"].items():
        if len(destinations) == 1:
            lane_texts = [None]
        else:
            lane_texts = _split_word_mif_into_byte_lanes(plan["staged_mifs"][memory])
        records = []
        for destination, lane_text in zip(destinations, lane_texts):
            if lane_text is not None:
                destination.write_text(lane_text, encoding="utf-8")
            records.append({
                "path": _repo_relative(repo_root, destination),
                "sha256": _sha256(destination),
            })
        bound[memory] = records

    qsf = project_dir / manifest["project_files"]["qsf"]
    with qsf.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(_qsf_mif_assignment_text(plan))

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
        "bound_mifs": bound,
        "memory_init_bindings": manifest["software_image"]["init_bindings"],
        "sources": copied,
    }
    plan["materialization_manifest"].parent.mkdir(parents=True, exist_ok=True)
    plan["materialization_manifest"].write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return payload


def _generate_adc_ip(plan: dict, quartus_tool: str) -> dict:
    """Generate vendor IP only inside the freshly materialized project."""
    adc = plan["manifest"].get("adc_ip")
    if adc is None:
        return {"required": False, "ok": True}
    executable = shutil.which(adc["tool"])
    if executable is None:
        sibling = Path(quartus_tool).resolve().parent.parent / "sopc_builder" / "bin"
        candidate = sibling / ("qsys-generate.exe" if os.name == "nt" else "qsys-generate")
        if candidate.is_file():
            executable = str(candidate)
    if executable is None:
        raise QuartusFlowError("qsys-generate is missing; install Quartus 25.1 Platform Designer")
    command = [executable, adc["source"], "--synthesis=VERILOG",
               f"--output-directory={adc['output']}"]
    result = _run_command(command, plan["project_dir"], 300)
    log = plan["flow_root"] / "reports" / "adc-ip.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(result.get("output") or "", encoding="utf-8")
    if not result.get("ok") or not (plan["project_dir"] / adc["qip"]).is_file():
        raise QuartusFlowError(f"ADC IP generation failed; inspect {log}")
    return {"required": True, "ok": True, "command": command, "log": str(log)}


def _qsf_mif_assignment_text(plan: dict) -> str:
    project_dir = plan["project_dir"]
    lines = [
        "",
        "# Builder-materialized bound software image inputs (Issue #32).",
        *[
            "set_global_assignment -name MIF_FILE "
            + destination.relative_to(project_dir).as_posix()
            for destinations in plan["bound_mifs"].values()
            for destination in destinations
        ],
        "",
    ]
    return "\n".join(lines)


def _json_mapping(path: Path, label: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise QuartusFlowError(f"{label} is unavailable or invalid: {exc}") from exc
    if not isinstance(value, dict):
        raise QuartusFlowError(f"{label} must contain a JSON mapping")
    return value


def _digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _post_quartus_qsf_compatibility(
    source: Path, destination: Path, plan: dict
) -> Tuple[bool, List[str]]:
    """Allow only the QSF metadata assignments Quartus Lite appends itself."""
    expected = (
        source.read_text(encoding="utf-8") + _qsf_mif_assignment_text(plan)
    ).splitlines()
    actual = destination.read_text(encoding="utf-8").splitlines()
    while expected and not expected[-1]:
        expected.pop()
    while actual and not actual[-1]:
        actual.pop()
    if actual[:len(expected)] != expected:
        return False, []
    vendor_lines = actual[len(expected):]
    while vendor_lines and not vendor_lines[0]:
        vendor_lines.pop(0)
    allowed = (
        re.compile(
            r'^set_global_assignment -name LAST_QUARTUS_VERSION "[^"]+"$'
        ),
        re.compile(
            r'^set_global_assignment -name RESERVE_ALL_UNUSED_PINS_NO_OUTPUT_GND '
            r'"AS INPUT TRI-STATED"$'
        ),
    )
    if len(vendor_lines) != len(set(vendor_lines)):
        return False, vendor_lines
    if any(not any(pattern.fullmatch(line) for pattern in allowed)
           for line in vendor_lines):
        return False, vendor_lines
    return True, vendor_lines


def _link_or_reparse(path: Path) -> bool:
    if path.is_symlink():
        return True
    if os.name == "nt" and path.exists():
        attributes = os.stat(path, follow_symlinks=False).st_file_attributes
        return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    return False


def _directory_fingerprint(repo_root: Path, root: Path) -> dict:
    """Bind a generated directory to a deterministic inventory and content digest."""
    evidence = {
        "path": _repo_relative(repo_root, root),
        "present": root.is_dir(),
        "file_count": 0,
        "sha256": None,
        "ok": False,
        "failures": [],
    }
    if not root.is_dir():
        evidence["failures"].append("directory is missing")
        return evidence
    try:
        _reject_links_in_tree(root)
    except (OSError, QuartusFlowError) as exc:
        evidence["failures"].append(str(exc))
        return evidence
    records = []
    try:
        for current, directories, files in os.walk(root, followlinks=False):
            directories.sort()
            current_path = Path(current)
            for name in sorted(files):
                path = current_path / name
                if not path.is_file():
                    evidence["failures"].append(
                        f"directory entry is not a regular file: {path}"
                    )
                    continue
                records.append({
                    "path": path.relative_to(root).as_posix(),
                    "sha256": _sha256(path),
                })
    except OSError as exc:
        evidence["failures"].append(f"unable to hash directory: {exc}")
        return evidence
    evidence["file_count"] = len(records)
    if not records:
        evidence["failures"].append("directory is empty")
        return evidence
    evidence["sha256"] = _digest_bytes(
        json.dumps(records, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    evidence["ok"] = not evidence["failures"]
    return evidence


def _same_fingerprint(recorded: object, current: dict) -> bool:
    return (
        isinstance(recorded, dict)
        and recorded.get("ok") is True
        and current.get("ok") is True
        and recorded.get("file_count") == current.get("file_count")
        and recorded.get("sha256") == current.get("sha256")
    )


def _processed_mif_paths(output: str) -> List[str]:
    """Return only paths from Quartus' affirmative MIF-processing records."""
    processed = []
    for line in output.splitlines():
        match = _PROCESSED_MIF_RE.fullmatch(line)
        if not match:
            continue
        payload = match.group(1)
        if " File: " in payload:
            payload = payload.split(" File: ", 1)[0]
        processed.append(payload.strip().replace("\\", "/").lower())
    return processed


def _mif_was_processed(
    project_dir: Path, project_relative_path: str, processed_paths: List[str]
) -> bool:
    expected_relative = project_relative_path.replace("\\", "/").lower()
    expected_absolute = (
        project_dir / Path(project_relative_path)
    ).resolve().as_posix().lower()
    return any(
        actual in (expected_relative, expected_absolute) for actual in processed_paths
    )


def _base_compile_compatibility(repo_root: Path, plan: dict) -> Tuple[dict, dict]:
    """Prove that the selected full-compile database is current and usable."""
    base = plan["base_plan"]
    evidence = {
        "required": True,
        "checked": True,
        "ok": False,
        "selector": plan["base_selector"],
        "flow": base["flow"],
        "report": _repo_relative(repo_root, plan["base_report"]),
        "materialization_manifest": _repo_relative(
            repo_root, base["materialization_manifest"]
        ),
        "design_fingerprint": None,
        "project_fingerprint": None,
        "database_sha256": None,
        "base_sof_sha256": None,
        "vendor_qsf_assignments": [],
        "failures": [],
    }
    failures = evidence["failures"]
    try:
        report = _json_mapping(plan["base_report"], "base full-compile report")
        materialized = _json_mapping(
            base["materialization_manifest"],
            "base full-compile materialization manifest",
        )
    except QuartusFlowError as exc:
        failures.append(str(exc))
        return evidence, {}

    expected_report = {
        "schema": FLOW_SCHEMA,
        "target": "quartus_full_compile",
        "flow": "quartus_full_compile",
        "selector": plan["base_selector"],
        "project": plan["project"],
        "status": "success",
        "ok": True,
    }
    for key, expected in expected_report.items():
        if report.get(key) != expected:
            failures.append(
                f"base full-compile report {key} must be {expected!r}"
            )
    if report.get("returncode") != 0 or report.get("timed_out"):
        failures.append("base full-compile report does not record a clean tool exit")
    timing = report.get("timing")
    if not isinstance(timing, dict):
        failures.append("base full-compile timing evidence must be a mapping")
        timing = {}
    if timing.get("ok") is not True:
        failures.append("base full compile lacks passing timing evidence")
    memory_initialization = report.get("memory_initialization")
    if not isinstance(memory_initialization, dict):
        failures.append("base full-compile memory evidence must be a mapping")
        memory_initialization = {}
    if memory_initialization.get("ok") is not True:
        failures.append("base full compile lacks passing memory-binding evidence")

    expected_materialized = {
        "schema": MATERIALIZATION_SCHEMA,
        "flow": "quartus_full_compile",
        "selector": plan["base_selector"],
        "project": plan["project"],
        "project_dir": _repo_relative(repo_root, base["project_dir"]),
    }
    for key, expected in expected_materialized.items():
        if materialized.get(key) != expected:
            failures.append(
                f"base materialization {key} must be {expected!r}"
            )
    if (
        materialized.get("memory_init_bindings")
        != plan["manifest"]["software_image"]["init_bindings"]
    ):
        failures.append("base memory-init bindings differ from the current board contract")

    source_records = materialized.get("sources")
    if not isinstance(source_records, list):
        failures.append("base materialization has no source records")
        source_records = []
    by_source = {
        record.get("source"): record
        for record in source_records
        if isinstance(record, dict) and isinstance(record.get("source"), str)
    }
    expected_sources = {
        _repo_relative(repo_root, source): source
        for source in base["source_paths"]
    }
    if set(by_source) != set(expected_sources):
        failures.append("base source set differs from the current Quartus design inputs")
    fingerprint_records = []
    qsf_source = (
        repo_root / BOARD_MANIFEST.parent
        / plan["manifest"]["project_files"]["qsf"]
    ).resolve()
    for relative, source in expected_sources.items():
        record = by_source.get(relative)
        if record is None:
            continue
        materialized_value = record.get("materialized")
        if not isinstance(materialized_value, str):
            failures.append(f"base source record has no materialized path: {relative}")
            continue
        try:
            destination = _safe_relative_path(
                repo_root, materialized_value, "base materialized source"
            )
            destination.relative_to(base["project_root"].resolve())
        except (QuartusFlowError, ValueError):
            failures.append(f"base materialized source escapes its project: {relative}")
            continue
        if not destination.is_file():
            failures.append(f"base materialized source is missing: {materialized_value}")
            continue
        is_qsf = source.resolve() == qsf_source
        expected_hash = (
            _digest_bytes(
                source.read_bytes()
                + _qsf_mif_assignment_text(base).encode("utf-8")
            )
            if is_qsf else _sha256(source)
        )
        recorded_hash = record.get("sha256")
        if recorded_hash != expected_hash:
            failures.append(f"base design input changed after full compile: {relative}")
        if is_qsf:
            compatible, vendor_lines = _post_quartus_qsf_compatibility(
                source, destination, base
            )
            evidence["vendor_qsf_assignments"] = vendor_lines
            if not compatible:
                failures.append(
                    "base QSF contains changes beyond allowed Quartus-managed metadata"
                )
        elif recorded_hash != _sha256(destination):
            failures.append(f"base materialized source hash is stale: {relative}")
        fingerprint_records.append({"path": relative, "sha256": expected_hash})

    base_bound = materialized.get("bound_mifs")
    if not isinstance(base_bound, dict):
        failures.append("base materialization has no bound MIF records")
        base_bound = {}
    for memory, destinations in base["bound_mifs"].items():
        records = base_bound.get(memory)
        if not isinstance(records, list) or len(records) != len(destinations):
            failures.append(f"base materialization has incomplete {memory} MIF bindings")
            continue
        for record, destination in zip(records, destinations):
            expected_path = _repo_relative(repo_root, destination)
            if not isinstance(record, dict) or record.get("path") != expected_path:
                failures.append(f"base materialization maps {memory} to an unexpected path")
                continue
            if not destination.is_file() or record.get("sha256") != _sha256(destination):
                failures.append(f"base bound MIF is missing or stale: {expected_path}")

    current_project = _directory_fingerprint(repo_root, base["project_root"])
    recorded_project = report.get("project_fingerprint")
    if not _same_fingerprint(recorded_project, current_project):
        failures.append(
            "base full-compile project is stale or substituted; rerun full compile"
        )
    else:
        evidence["project_fingerprint"] = current_project["sha256"]

    database = base["project_dir"] / "db"
    current_database = _directory_fingerprint(repo_root, database)
    recorded_database = report.get("database")
    if not current_database["ok"]:
        failures.append(
            "base full-compile fitted database is missing or empty; rerun full compile"
        )
    elif not _same_fingerprint(recorded_database, current_database):
        failures.append(
            "base full-compile fitted database is stale or substituted; rerun full compile"
        )
    else:
        evidence["database_sha256"] = current_database["sha256"]

    artifacts = report.get("artifacts")
    if not isinstance(artifacts, dict):
        failures.append("base full-compile artifacts evidence must be a mapping")
        artifacts = {}
    for name, path in base["outputs"].items():
        artifact = artifacts.get(name)
        expected_path = _repo_relative(repo_root, path)
        if (
            not isinstance(artifact, dict)
            or not path.is_file()
            or artifact.get("path") != expected_path
            or artifact.get("present") is not True
            or artifact.get("sha256") != _sha256(path)
        ):
            failures.append(f"base full-compile artifact is missing or stale: {name}")
    current_timing = _timing_evidence(repo_root, base, "")
    if current_timing["ok"] is not True:
        failures.append(
            "current base timing reports fail independent validation: "
            + "; ".join(current_timing["failures"])
        )
    current_memory = _memory_initialization_evidence(repo_root, base)
    if current_memory["ok"] is not True:
        failures.append(
            "current base RAM-initialization report fails independent validation: "
            + "; ".join(current_memory["failures"])
        )
    base_sof = base["outputs"].get(f"{plan['project']}.sof")
    if base_sof is not None and base_sof.is_file():
        evidence["base_sof_sha256"] = _sha256(base_sof)
    evidence["design_fingerprint"] = _digest_bytes(
        json.dumps(
            fingerprint_records, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    )
    evidence["ok"] = not failures
    return evidence, materialized


def validate_fitted_base(repo_root: Path, base_selector: str) -> dict:
    """Read-only authentication of a fitted base against the current board contract."""

    plan = build_reload_plan(repo_root, base_selector, base_selector)
    evidence, _ = _base_compile_compatibility(repo_root, plan)
    return evidence


def _reject_links_in_tree(root: Path) -> None:
    if _link_or_reparse(root):
        raise QuartusFlowError(
            f"base full-compile project contains a link/reparse entry: {root}"
        )
    for current, directories, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        for name in [*directories, *files]:
            candidate = current_path / name
            if _link_or_reparse(candidate):
                raise QuartusFlowError(
                    f"base full-compile project contains a link/reparse entry: {candidate}"
                )


def _verify_copied_base_project(repo_root: Path, plan: dict) -> None:
    report = _json_mapping(plan["base_report"], "base full-compile report")
    recorded = report.get("project_fingerprint")
    current = _directory_fingerprint(repo_root, plan["project_root"])
    if not _same_fingerprint(recorded, current):
        raise QuartusFlowError(
            "isolated base-project copy does not match the authenticated full compile"
        )


def _verify_reload_materialization(
    repo_root: Path, plan: dict, materialization: dict
) -> None:
    manifest = _safe_relative_path(
        repo_root,
        materialization["software_image_manifest"],
        "software image manifest",
    )
    if (
        not manifest.is_file()
        or _sha256(manifest) != materialization["software_image_manifest_sha256"]
        or _json_mapping(manifest, "software image manifest")
        != materialization["software_image"]
    ):
        raise QuartusFlowError("generated software image manifest changed after validation")
    generated_artifacts = materialization["software_image"]["artifacts"]
    for memory, staged_value in materialization["staged_mifs"].items():
        staged = _safe_relative_path(repo_root, staged_value, "staged MIF")
        expected_hash = generated_artifacts[f"{memory}_mif"]["sha256"]
        if not staged.is_file() or _sha256(staged) != expected_hash:
            raise QuartusFlowError(
                f"staged {memory} MIF differs from the validated generated image"
            )
    for records in materialization["bound_mifs"].values():
        for record in records:
            path = _safe_relative_path(repo_root, record["path"], "reloaded bound MIF")
            if not path.is_file() or _sha256(path) != record["sha256"]:
                raise QuartusFlowError(
                    f"reloaded bound MIF differs from materialization: {record['path']}"
                )


def _stage_reload_image(
    repo_root: Path,
    plan: dict,
    software_report: dict,
    expected_backend: str,
    base_materialization: dict,
) -> dict:
    memories = plan["manifest"]["software_image"]["required_memories"]
    generated = _validate_generated_image(
        repo_root, plan["selector"], software_report, memories, expected_backend
    )
    staged = {}
    artifacts = software_report["artifacts"]
    for memory, destination in plan["staged_mifs"].items():
        source = _safe_relative_path(repo_root, artifacts[f"{memory}_mif"], memory)
        expected_hash = generated["artifacts"][f"{memory}_mif"]["sha256"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        if _sha256(destination) != expected_hash:
            raise QuartusFlowError(
                f"staged {memory} MIF differs from the validated generated image"
            )
        staged[memory] = _repo_relative(repo_root, destination)
    manifest_path = _safe_relative_path(
        repo_root,
        software_report["artifacts"]["image_manifest"],
        "software image manifest",
    )
    if _json_mapping(manifest_path, "software image manifest") != generated:
        raise QuartusFlowError(
            "generated software image manifest changed during reload staging"
        )
    bound = {}
    for memory, destinations in plan["bound_mifs"].items():
        lane_texts = (
            [None]
            if len(destinations) == 1
            else _split_word_mif_into_byte_lanes(plan["staged_mifs"][memory])
        )
        records = []
        for destination, lane_text in zip(destinations, lane_texts):
            if lane_text is not None:
                destination.write_text(lane_text, encoding="utf-8")
            records.append({
                "path": _repo_relative(repo_root, destination),
                "sha256": _sha256(destination),
            })
        bound[memory] = records
    payload = {
        "schema": RELOAD_MATERIALIZATION_SCHEMA,
        "flow": RELOAD_FLOW,
        "selector": plan["selector"],
        "base_selector": plan["base_selector"],
        "project": plan["project"],
        "project_dir": _repo_relative(repo_root, plan["project_dir"]),
        "base_flow": "quartus_full_compile",
        "base_materialization_manifest": _repo_relative(
            repo_root, plan["base_plan"]["materialization_manifest"]
        ),
        "base_bound_mifs": base_materialization.get("bound_mifs"),
        "base_software_image_manifest_sha256": base_materialization.get(
            "software_image_manifest_sha256"
        ),
        "software_image_manifest": software_report["artifacts"]["image_manifest"],
        "software_image_manifest_sha256": _sha256(manifest_path),
        "software_image": generated,
        "staged_mifs": staged,
        "bound_mifs": bound,
        "memory_init_bindings": plan["manifest"]["software_image"]["init_bindings"],
    }
    plan["materialization_manifest"].parent.mkdir(parents=True, exist_ok=True)
    plan["materialization_manifest"].write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return payload


def _bound_hashes(materialization: dict) -> List[str]:
    bound = materialization.get("bound_mifs", {})
    return [
        record.get("sha256", "")
        for memory in sorted(bound)
        for record in bound.get(memory, [])
        if isinstance(record, dict)
    ]


def _run_command(command: List[str], cwd: Path, timeout: int) -> dict:
    return process_runner.run_command(command, cwd, timeout)


def _ram_summary_rows(lines: List[str]) -> List[dict]:
    rows = []
    for line in lines:
        columns = [column.strip() for column in line.split(";")]
        if len(columns) < 4:
            continue
        hierarchy = columns[1]
        if not hierarchy.endswith("|ALTSYNCRAM"):
            continue
        rows.append({
            "hierarchy": hierarchy,
            "init_file": columns[-2],
            "line": line.strip(),
        })
    return rows


def _memory_initialization_evidence(repo_root: Path, plan: dict) -> dict:
    report_path = plan["outputs"].get(f"{plan['project']}.map.rpt")
    evidence = {
        "required": True,
        "checked": False,
        "ok": False,
        "report": _repo_relative(repo_root, report_path),
        "bindings": {},
        "failures": [],
    }
    if report_path is None or not report_path.is_file():
        evidence["failures"].append("analysis/synthesis RAM report is missing")
        return evidence
    evidence["checked"] = True
    lines = report_path.read_text(encoding="utf-8", errors="replace").splitlines()
    width_warnings = [
        line.strip() for line in lines if "Warning (113018)" in line
    ]
    rows = _ram_summary_rows(lines)
    if width_warnings:
        evidence["failures"].append(
            "Quartus truncated initialization data because a MIF width did not match RAM width"
        )
    for memory, destinations in plan["bound_mifs"].items():
        files = []
        summary_lines = []
        hierarchies = plan["manifest"]["software_image"]["init_bindings"][memory][
            "ram_summary_hierarchies"
        ]
        for destination, expected_hierarchy in zip(destinations, hierarchies):
            expected = destination.relative_to(plan["project_dir"]).as_posix()
            mappings = [
                row["line"] for row in rows
                if row["init_file"] == expected
                and expected_hierarchy in row["hierarchy"]
            ]
            files.append({
                "init_file": expected,
                "expected_hierarchy": expected_hierarchy,
                "mapped_instances": len(mappings),
            })
            summary_lines.extend(mappings)
            if not mappings:
                evidence["failures"].append(
                    f"analysis/synthesis RAM summary does not bind {memory} to {expected} "
                    f"under expected hierarchy {expected_hierarchy}"
                )
        evidence["bindings"][memory] = {
            "init_files": files,
            "mapped_instances": len(summary_lines),
            "summary_lines": summary_lines,
        }
    evidence["ok"] = not evidence["failures"]
    return evidence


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
    if report.get("base_selector"):
        lines.insert(4, f"- Fitted base selector: `{report['base_selector']}`")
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
                "sha256": _sha256(path) if path.is_file() else None,
            }
            for name, path in plan["outputs"].items()
        },
        "project_fingerprint": {
            "path": _repo_relative(repo_root, plan["project_root"]),
            "present": False,
            "file_count": 0,
            "sha256": None,
            "ok": False,
            "failures": ["not checked"],
        },
        "database": {
            "path": _repo_relative(repo_root, plan["project_dir"] / "db"),
            "present": False,
            "file_count": 0,
            "sha256": None,
            "ok": False,
            "failures": ["not checked"],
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
        "memory_initialization": {
            "required": True,
            "checked": False,
            "ok": None,
            "report": _repo_relative(
                repo_root, plan["outputs"][f"{plan['project']}.map.rpt"]
            ),
            "bindings": {},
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
        report["adc_ip"] = _generate_adc_ip(plan, resolved_tool)
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        report["reason"] = f"Quartus project materialization failed: {exc}"
        return report
    report["written"].append(
        _repo_relative(repo_root, plan["materialization_manifest"])
    )
    report["written"].extend(
        _repo_relative(repo_root, path) for path in plan["staged_mifs"].values()
    )
    staged_paths = set(plan["staged_mifs"].values())
    report["written"].extend(
        _repo_relative(repo_root, path)
        for paths in plan["bound_mifs"].values()
        for path in paths
        if path not in staged_paths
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
            "sha256": _sha256(path) if path.is_file() else None,
        }
        for name, path in plan["outputs"].items()
    }
    if plan["flow"] == "quartus_full_compile":
        report["project_fingerprint"] = _directory_fingerprint(
            repo_root, plan["project_root"]
        )
        report["database"] = _directory_fingerprint(
            repo_root, plan["project_dir"] / "db"
        )
    report["missing_artifacts"] = [
        name for name, artifact in report["artifacts"].items()
        if not artifact["present"]
    ]
    report["timing"] = _timing_evidence(repo_root, plan, output)
    report["memory_initialization"] = _memory_initialization_evidence(
        repo_root, plan
    )
    timing_ok = (
        not report["timing"]["required"] or report["timing"]["ok"] is True
    )
    generated_outputs_ok = (
        plan["flow"] != "quartus_full_compile"
        or (
            report["project_fingerprint"]["ok"] is True
            and report["database"]["ok"] is True
        )
    )
    report["ok"] = (
        bool(result.get("ok"))
        and not report["missing_artifacts"]
        and timing_ok
        and generated_outputs_ok
        and report["memory_initialization"]["ok"] is True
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
    elif plan["flow"] == "quartus_full_compile" and not generated_outputs_ok:
        failures = [
            *report["project_fingerprint"]["failures"],
            *report["database"]["failures"],
        ]
        report["reason"] = (
            "Quartus full compile did not produce authenticated project/database evidence: "
            + "; ".join(failures)
        )
    elif not report["memory_initialization"]["ok"]:
        report["reason"] = (
            "Quartus synthesis did not prove selected-image RAM initialization: "
            + "; ".join(report["memory_initialization"]["failures"])
        )
    else:
        report["reason"] = "Quartus flow completed with every required output"
    _write_reports(repo_root, plan, report, output)
    return report


def _assembler_evidence(repo_root: Path, plan: dict) -> dict:
    report_path = plan["outputs"][f"{plan['project']}.asm.rpt"]
    sof_path = plan["outputs"][f"{plan['project']}.sof"]
    evidence = {
        "checked": True,
        "ok": False,
        "report": _repo_relative(repo_root, report_path),
        "report_sha256": None,
        "sof": _repo_relative(repo_root, sof_path),
        "sof_sha256": None,
        "sof_size_bytes": 0,
        "failures": [],
    }
    if not report_path.is_file() or report_path.stat().st_size == 0:
        evidence["failures"].append("fresh assembler report is missing or empty")
    else:
        report_text = report_path.read_text(encoding="utf-8", errors="replace")
        evidence["report_sha256"] = _sha256(report_path)
        if not _ASSEMBLER_STATUS_RE.search(report_text):
            evidence["failures"].append(
                "fresh assembler report lacks a Successful status"
            )
        if not _ASSEMBLER_SUCCESS_RE.search(report_text):
            evidence["failures"].append(
                "fresh assembler report lacks the zero-error success summary"
            )
        if _QUARTUS_ERROR_RE.search(report_text):
            evidence["failures"].append("fresh assembler report contains an error")
    if not sof_path.is_file():
        evidence["failures"].append("fresh reload SOF is missing")
    else:
        evidence["sof_size_bytes"] = sof_path.stat().st_size
        evidence["sof_sha256"] = _sha256(sof_path)
        if evidence["sof_size_bytes"] < MIN_RELOAD_SOF_BYTES:
            evidence["failures"].append(
                "fresh reload SOF is empty or implausibly truncated "
                f"({evidence['sof_size_bytes']} bytes)"
            )
    evidence["ok"] = not evidence["failures"]
    return evidence


def run_mif_reload(
    repo_root: Path,
    selector: str,
    software_image_action: Callable[..., dict],
    dry_run: bool = False,
    software_toolchain: str = "native",
    tool_resolver: Callable[[str], Optional[str]] = shutil.which,
    command_runner: Callable[[List[str], Path, int], dict] = _run_command,
    base_selector: Optional[str] = None,
) -> dict:
    """Refresh initialized memories in an explicitly selected compatible fit."""
    base_selector = base_selector or selector
    invalidated_previous_output = False
    if not dry_run:
        try:
            flow_root = _flow_root_for_attempt(repo_root, selector, RELOAD_FLOW)
            invalidated_previous_output = _invalidate_previous_output(
                repo_root, {"flow_root": flow_root}
            )
        except (OSError, QuartusFlowError) as exc:
            return {
                "schema": FLOW_SCHEMA,
                "target": RELOAD_FLOW,
                "flow": RELOAD_FLOW,
                "selector": selector,
                "runner": "self-hosted",
                "dry_run": False,
                "ok": False,
                "status": "failed",
                "reason": f"unable to invalidate previous MIF-reload output: {exc}",
                "written": [],
            }
    try:
        plan = build_reload_plan(repo_root, selector, base_selector)
        planned_image = software_image_action(
            selector=selector,
            dry_run=True,
            toolchain_backend=software_toolchain,
        )
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        return {
            "schema": FLOW_SCHEMA,
            "target": RELOAD_FLOW,
            "flow": RELOAD_FLOW,
            "selector": selector,
            "base_selector": base_selector,
            "runner": "self-hosted",
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": str(exc),
            "invalidated_previous_output": invalidated_previous_output,
            "written": [],
        }

    resolved_tools = {
        stage: tool_resolver(tool)
        for stage, tool in plan["tools"].items()
    }
    commands = {}
    for stage, planned in plan["commands"].items():
        command = list(planned)
        if resolved_tools[stage]:
            command[0] = resolved_tools[stage]
        commands[stage] = command
    report = {
        "schema": FLOW_SCHEMA,
        "target": RELOAD_FLOW,
        "flow": RELOAD_FLOW,
        "selector": selector,
        "base_selector": base_selector,
        "project": plan["project"],
        "runner": "self-hosted",
        "dry_run": dry_run,
        "ok": False,
        "status": "failed",
        "reason": "not run",
        "tool": resolved_tools["database"] or plan["tools"]["database"],
        "tools": {
            stage: resolved_tools[stage] or plan["tools"][stage]
            for stage in plan["tools"]
        },
        "project_dir": _repo_relative(repo_root, plan["project_dir"]),
        "materialization_manifest": _repo_relative(
            repo_root, plan["materialization_manifest"]
        ),
        "base_project_dir": _repo_relative(
            repo_root, plan["base_plan"]["project_dir"]
        ),
        "software_image": _software_summary(planned_image),
        "software_toolchain": software_toolchain,
        "command": [
            *commands["database"], "&&", *commands["assembler"]
        ],
        "commands": {
            stage: {"command": command, "timeout_seconds": plan["timeouts"][stage]}
            for stage, command in commands.items()
        },
        "timeout_seconds": sum(plan["timeouts"].values()),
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
        "base_compatibility": {
            "required": True,
            "checked": False,
            "ok": None,
            "selector": base_selector,
            "flow": "quartus_full_compile",
            "report": _repo_relative(repo_root, plan["base_report"]),
            "materialization_manifest": _repo_relative(
                repo_root, plan["base_plan"]["materialization_manifest"]
            ),
            "failures": [],
        },
        "memory_initialization": {
            "required": True,
            "checked": False,
            "ok": None,
            "payload_changed": None,
            "bindings": {},
            "base_sof_sha256": None,
            "reloaded_sof_sha256": None,
            "failures": [],
        },
        "written": [],
    }
    if not planned_image.get("ok"):
        report["reason"] = (
            "software image input contract failed: "
            + (planned_image.get("reason") or planned_image.get("error", "unknown error"))
        )
        return report
    if dry_run:
        report.update(
            ok=True,
            status="planned",
            reason=(
                "dry-run validated the selected image, board reload contract, stable "
                "explicit compatible base path, and quartus_cdb/quartus_asm commands; "
                "real execution will require a passing compatible full compile"
            ),
        )
        return report
    missing_tools = [
        plan["tools"][stage] for stage, resolved in resolved_tools.items() if not resolved
    ]
    if missing_tools:
        report["reason"] = (
            "required Intel Quartus tools not found on PATH: "
            + ", ".join(missing_tools)
            + "; run on runner:self-hosted or use -dry_run"
        )
        return report

    compatibility, base_materialization = _base_compile_compatibility(
        repo_root, plan
    )
    report["base_compatibility"] = compatibility
    report["memory_initialization"]["base_sof_sha256"] = compatibility.get(
        "base_sof_sha256"
    )
    if not compatibility["ok"]:
        report["reason"] = (
            "matching base full compile is missing or incompatible: "
            + "; ".join(compatibility["failures"])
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
        _reject_links_in_tree(plan["base_plan"]["project_root"])
        plan["project_root"].parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(plan["base_plan"]["project_root"], plan["project_root"])
        _verify_copied_base_project(repo_root, plan)
        materialization = _stage_reload_image(
            repo_root,
            plan,
            built_image,
            software_toolchain,
            base_materialization,
        )
        for output in plan["outputs"].values():
            if output.exists():
                output.unlink()
    except (OSError, QuartusFlowError, json.JSONDecodeError) as exc:
        report["reason"] = f"MIF-reload materialization failed: {exc}"
        return report
    report["written"].append(
        _repo_relative(repo_root, plan["materialization_manifest"])
    )
    report["written"].extend(
        record["path"]
        for memory in materialization["bound_mifs"].values()
        for record in memory
    )
    payload_changed = (
        _bound_hashes(base_materialization) != _bound_hashes(materialization)
    )
    report["memory_initialization"]["payload_changed"] = payload_changed

    try:
        _verify_reload_materialization(repo_root, plan, materialization)
    except (OSError, QuartusFlowError) as exc:
        report["reason"] = (
            "MIF-reload materialization changed before Quartus execution: " + str(exc)
        )
        return report
    results = {}
    outputs = []
    database_result = command_runner(
        commands["database"], plan["project_dir"], plan["timeouts"]["database"]
    )
    results["database"] = database_result
    outputs.append("[quartus_cdb --update_mif]\n" + (database_result.get("output") or ""))
    failure_pattern = re.compile(
        r"(?:Error \(|cannot find memory initialization|can't find memory initialization|"
        r"setting all initial values to 0)",
        re.IGNORECASE,
    )
    database_output = database_result.get("output") or ""
    processed_mif_paths = _processed_mif_paths(database_output)
    expected_processed_mifs = [
        path.relative_to(plan["project_dir"]).as_posix()
        for records in materialization["bound_mifs"].values()
        for record in records
        for path in [
            _safe_relative_path(repo_root, record["path"], "reloaded bound MIF")
        ]
    ]
    database_reported_all_mifs = (
        len(processed_mif_paths) == len(expected_processed_mifs)
        and len(set(processed_mif_paths)) == len(processed_mif_paths)
        and all(
            _mif_was_processed(plan["project_dir"], expected, processed_mif_paths)
            for expected in expected_processed_mifs
        )
        and all(
            any(_mif_was_processed(plan["project_dir"], expected, [actual])
                for expected in expected_processed_mifs)
            for actual in processed_mif_paths
        )
    )
    if (database_result.get("ok") and not failure_pattern.search(database_output)
            and database_reported_all_mifs):
        assembler_result = command_runner(
            commands["assembler"],
            plan["project_dir"],
            plan["timeouts"]["assembler"],
        )
        results["assembler"] = assembler_result
        outputs.append("[quartus_asm]\n" + (assembler_result.get("output") or ""))
    else:
        report["memory_initialization"]["failures"].append(
            "quartus_cdb did not complete a clean update_mif operation"
        )

    combined_output = "\n".join(outputs)
    for stage, result in results.items():
        report["commands"][stage].update({
            "ok": bool(result.get("ok")),
            "returncode": result.get("returncode"),
            "timed_out": bool(result.get("timed_out")),
            "cleanup_ok": result.get("cleanup_ok"),
            "output_tail": "\n".join(
                (result.get("output") or "").strip().splitlines()[-20:]
            ),
        })
    report["returncode"] = list(results.values())[-1].get("returncode")
    report["timed_out"] = any(bool(item.get("timed_out")) for item in results.values())
    cleanup_values = [item.get("cleanup_ok") for item in results.values()]
    report["cleanup_ok"] = False if False in cleanup_values else (
        True if True in cleanup_values else None
    )
    report["output_tail"] = "\n".join(combined_output.strip().splitlines()[-30:])
    report["artifacts"] = {
        name: {
            "path": _repo_relative(repo_root, path),
            "present": path.is_file(),
            "size_bytes": path.stat().st_size if path.is_file() else 0,
            "sha256": _sha256(path) if path.is_file() else None,
        }
        for name, path in plan["outputs"].items()
    }
    report["missing_artifacts"] = [
        name for name, artifact in report["artifacts"].items()
        if not artifact["present"]
    ]
    memory = report["memory_initialization"]
    report["assembler"] = _assembler_evidence(repo_root, plan)
    memory["failures"].extend(report["assembler"]["failures"])
    memory["checked"] = True
    for memory_name, records in materialization["bound_mifs"].items():
        binding_records = []
        for record in records:
            path = _safe_relative_path(
                repo_root, record["path"], "reloaded bound MIF"
            )
            relative = path.relative_to(plan["project_dir"]).as_posix()
            processed = _mif_was_processed(
                plan["project_dir"], relative, processed_mif_paths
            )
            binding_records.append({
                "path": record["path"],
                "project_relative_path": relative,
                "sha256": record["sha256"],
                "quartus_cdb_processed": processed,
            })
            if not processed:
                memory["failures"].append(
                    f"quartus_cdb did not report processing bound MIF: {relative}"
                )
        memory["bindings"][memory_name] = binding_records

    sof = plan["outputs"].get(f"{plan['project']}.sof")
    if sof is not None and sof.is_file():
        memory["reloaded_sof_sha256"] = _sha256(sof)
    if failure_pattern.search(combined_output):
        memory["failures"].append(
            "Quartus reported missing/invalid memory initialization evidence"
        )
    if (
        payload_changed
        and memory["base_sof_sha256"]
        and memory["reloaded_sof_sha256"] == memory["base_sof_sha256"]
    ):
        memory["failures"].append(
            "bound MIF payload changed but the regenerated SOF hash did not change"
        )
    for records in materialization["bound_mifs"].values():
        for record in records:
            path = _safe_relative_path(repo_root, record["path"], "reloaded bound MIF")
            if not path.is_file() or _sha256(path) != record["sha256"]:
                memory["failures"].append(
                    f"reloaded bound MIF was removed or changed: {record['path']}"
                )
    memory["ok"] = not memory["failures"] and not report["missing_artifacts"]
    commands_ok = (
        set(results) == {"database", "assembler"}
        and all(bool(item.get("ok")) for item in results.values())
    )
    report["ok"] = commands_ok and memory["ok"] is True
    report["status"] = "success" if report["ok"] else "failed"
    if memory["failures"]:
        report["reason"] = (
            "MIF reload did not prove refreshed memory initialization: "
            + "; ".join(memory["failures"])
        )
    elif not commands_ok:
        failed_stage = next(
            (stage for stage in ("database", "assembler")
             if not results.get(stage, {}).get("ok")),
            "database",
        )
        report["reason"] = f"{plan['tools'][failed_stage]} failed or timed out"
    elif report["missing_artifacts"]:
        report["reason"] = (
            "MIF reload completed but required outputs are missing: "
            + ", ".join(report["missing_artifacts"])
        )
    elif not memory["ok"]:
        report["reason"] = (
            "MIF reload did not prove refreshed memory initialization or required "
            "artifacts"
        )
    else:
        report["reason"] = (
            "compatible full-compile database updated from the selected image and "
            "a fresh SOF was assembled"
        )
    _write_reports(repo_root, plan, report, combined_output)
    return report
