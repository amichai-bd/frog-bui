#!/usr/bin/env python3
"""FROG Python builder bootstrap entrypoint.

This is the first repo-local builder slice. It keeps hosted CI behavior small:
run the existing host dependency check, verify that builder-owned config seeds
exist, and report the target taxonomy that later issues will fill in.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ci_check import host_check, rtl_structure_check  # noqa: E402
from tools.build import memory_map  # noqa: E402
from tools.build import rv32i_conformance  # noqa: E402
from tools.build import software_image  # noqa: E402
from tools.build import quartus_flow  # noqa: E402
from tools.build import fpga_program  # noqa: E402
from tools.stats import ci_stats  # noqa: E402

_ANSI_RESET = "\033[0m"
_ANSI_GREEN = "\033[32m"
_ANSI_RED = "\033[31m"
_ANSI_YELLOW = "\033[33m"
_ANSI_BOLD = "\033[1m"
_ANSI_DIM = "\033[2m"
_SIM_ERROR_RE = re.compile(
    r"(?i)(\*\*\s*error|\berror:|\bfatal:|\bfailed\b|undefined variable|"
    r"syntax error|near\s+\".+\":)"
)
_MODELSIM_PATH_REASON = (
    "ModelSim tools vlib/vlog/vsim not found on PATH; issue #15 directed "
    "smoke requires a local ASE/Questa install"
)
_MODELSIM_PATH_REASON_RE = re.compile(
    r"ModelSim\s+tools\s+vlib/vlog/vsim\s+not\s+found\s+on\s*PATH\s*;\s*"
    r"issue\s+#15\s+directed\s+smoke\s+requires\s+a\s+local\s+"
    r"ASE/Questa\s+install",
    re.IGNORECASE,
)

FRIENDLY_TEST_ACTIONS = {
    "uart-host-smoke": ["-uart_host_smoke"],
    # Compatibility alias for pre-#214 automation.
    "uart-debug-smoke": ["-uart_host_smoke"],
    "mmio-register-smoke": ["-mmio_smoke"],
    "csr-trap-smoke": ["-csr_smoke"],
    "regfile-structure-smoke": ["-regfile_smoke"],
    "ps2-keyboard-smoke": ["-ps2_smoke"],
    "vga-display-smoke": ["-vga_smoke"],
    "cpu-rv32i-smoke": ["-rv32i_smoke"],
    "cpu-rv32i-conformance": [
        "-rv32i_conformance", "-level", "all",
    ],
    "cpu-dv-compile": ["-dv_compile", "-simulator"],
    "c-smoke": ["-software_image_sim", "-selector", "c-smoke"],
    "mmio-basic": ["-software_image_sim", "-selector", "mmio-basic"],
    "vga-pixel-smoke": [
        "-software_image_sim", "-selector", "vga-pixel-smoke",
    ],
    "illegal-trap-runtime": [
        "-software_image_sim", "-selector", "illegal-trap-runtime",
    ],
    "console-demo": ["-software_image_sim", "-selector", "console-demo"],
}

FRIENDLY_FPGA_ACTIONS = {
    "synth": "-quartus_synth",
    "full": "-quartus_full_compile",
    "full-compile": "-quartus_full_compile",
    "reload": "-mif_reload",
    "mif-reload": "-mif_reload",
    "program": "-safe_program",
    "safe-program": "-safe_program",
}

DIRECT_FPGA_ACTION_DESCRIPTIONS = {
    "quartus_synth": (
        "Analyze and synthesize the selected DE10-Lite design with Quartus. "
        "This checks FPGA mapping but does not create the final SOF or program "
        "the board."
    ),
    "quartus_full_compile": (
        "Build a new DE10-Lite SOF from RTL and the selected software image. "
        "This runs Quartus but does not program the physical board."
    ),
    "mif_reload": (
        "Put the selected software-image MIF contents into an existing "
        "explicitly selected compatible fitted design and assemble a new SOF. "
        "This does not program the physical board."
    ),
}


def _repo_relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _color_enabled() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    stream = sys.stdout
    if not hasattr(stream, "isatty") or not stream.isatty():
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass
    return True


def _safe_print(text: str) -> None:
    """Print builder text without crashing on Windows legacy code pages."""
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        sys.stdout.buffer.write(
            (text + "\n").encode(encoding, errors="replace")
        )
        sys.stdout.buffer.flush()


def _paint(text: str, *codes: str) -> str:
    if not codes or not _color_enabled():
        return text
    return f"{''.join(codes)}{text}{_ANSI_RESET}"


def _status_ok(ok: bool) -> str:
    if ok:
        return _paint("PASS", _ANSI_BOLD, _ANSI_GREEN)
    return _paint("FAIL", _ANSI_BOLD, _ANSI_RED)


def _result_line(ok: bool) -> str:
    return f"RESULT: {_status_ok(ok)}"

_HUMAN_STATES = frozenset(
    {
        "PASS",
        "FAIL",
        "PLANNED",
        "NOT_RUN",
        "NOT_CHECKED",
        "NOT_APPLICABLE",
    }
)
_HUMAN_STATE_ALIASES = {
    "SUCCESS": "PASS",
    "PASSED": "PASS",
    "CONTRACT_PASS": "PASS",
    "VALIDATED": "PASS",
    "FAILED": "FAIL",
    "ERROR": "FAIL",
    "SKIPPED": "NOT_RUN",
}


def _human_state(value: object = None, *, ok: Optional[bool] = None,
                 dry_run: bool = False) -> str:
    """Return one explicit human-facing state without changing JSON values."""
    normalized = None
    if value is not None:
        normalized = str(value).strip().upper().replace("-", "_").replace(
            " ", "_"
        )
        normalized = _HUMAN_STATE_ALIASES.get(normalized, normalized)
    if normalized in {"NOT_RUN", "NOT_CHECKED", "NOT_APPLICABLE"}:
        return normalized
    if normalized == "FAIL" or ok is False:
        return "FAIL"
    if normalized == "PLANNED":
        return "PLANNED"
    if dry_run:
        return "PLANNED"
    if normalized in _HUMAN_STATES:
        return normalized
    if ok is not None:
        return "PASS"
    return "NOT_CHECKED"


def _human_result(report: dict) -> str:
    return _human_state(
        report.get("result", report.get("status")),
        ok=report.get("ok") if isinstance(report.get("ok"), bool) else None,
        dry_run=bool(report.get("dry_run")),
    )


def _paint_human_state(state: str) -> str:
    if state == "PASS":
        return _paint(state, _ANSI_BOLD, _ANSI_GREEN)
    if state == "FAIL":
        return _paint(state, _ANSI_BOLD, _ANSI_RED)
    if state == "PLANNED":
        return _paint(state, _ANSI_BOLD, _ANSI_YELLOW)
    return _paint(state, _ANSI_BOLD)


_CURRENT_REPORT_OUTPUTS = {}


def _register_current_paths(report: dict, *paths: object) -> None:
    entry = _CURRENT_REPORT_OUTPUTS.setdefault(id(report), (report, set()))
    for path in paths:
        if path:
            entry[1].add(_display_path(str(path)))


def _is_current_output_path(payload: dict, value: object) -> bool:
    if payload.get("dry_run") or not value:
        return False
    displayed = _display_path(str(value))
    written = {
        _display_path(str(item)) for item in payload.get("written", []) if item
    }
    entry = _CURRENT_REPORT_OUTPUTS.get(id(payload))
    registered = bool(
        entry and entry[0] is payload and displayed in entry[1]
    )
    return displayed in written or registered


def _current_detail_path(payload: dict) -> Optional[str]:
    """Return a report/log proven to belong to this invocation.

    A stable ``*_latest`` path is only current when the same report also
    records its unique stamped peer. Dry-runs are write-free and never expose
    a prior invocation's stable path.
    """
    if payload.get("dry_run"):
        return None
    for key in ("log", "summary_markdown", "summary_json",
                "report_markdown", "report_json"):
        value = payload.get(key)
        if _is_current_output_path(payload, value):
            return _display_path(str(value))
    if payload.get("log_stamped"):
        for key in ("log_latest", "log_path", "log_stamped"):
            value = payload.get(key)
            if value:
                return _display_path(str(value))
    for item in payload.get("written", []):
        displayed = _display_path(str(item))
        target = str(payload.get("target") or "").lower()
        if (
            target in _QUARTUS_EXECUTION_TARGETS and "/reports/" not in displayed
        ):
            continue
        if displayed.endswith((".md", ".json", ".log", ".rpt")):
            return displayed
    return None


def _summary_lines(
    *,
    what: str,
    report: dict,
    target: str = "NOT_APPLICABLE",
    hardware: str = "NOT_APPLICABLE",
    artifact: str = "NOT_APPLICABLE",
    next_action: str,
    details_payload: Optional[dict] = None,
) -> List[str]:
    details = _current_detail_path(details_payload or report)
    result = _human_result(report)
    lines = [
        what,
        f"RESULT: {_paint_human_state(result)}",
    ]
    if result == "FAIL":
        lines.extend([
            f"ERROR: {_human_error(report)}",
            f"FAILED AT: {_human_failed_at(report)}",
        ])
    lines.extend([
        f"TARGET: {target}",
        f"HARDWARE: {hardware}",
        f"ARTIFACT: {artifact}",
        f"NEXT: {next_action}",
        "DETAILS: " + (
            details
            or (
                "NOT_APPLICABLE (failure occurred before a detail log was created)"
                if _failure_precedes_detail_log(report)
                else "NOT_APPLICABLE"
            )
        ),
    ])
    return lines


_HUMAN_OUTCOMES = {
    "PASS": "completed successfully",
    "FAIL": "failed",
    "PLANNED": "planned only; nothing was executed",
    "NOT_RUN": "was not run",
    "NOT_CHECKED": "was not checked",
    "NOT_APPLICABLE": "does not apply",
}


def _human_target(report: dict, fallback: str) -> str:
    target = str(report.get("target") or fallback)
    selector = report.get("selector")
    level = report.get("level")
    if selector:
        return f"{target} / selector={selector}"
    if level:
        return f"{target} / level={level}"
    return target


def _human_hardware(report: dict) -> str:
    touched = report.get("hardware_touched")
    if touched is True:
        return "TOUCHED"
    if touched is False:
        return "NOT_TOUCHED"
    target = str(report.get("target") or "").lower()
    if "program" in target:
        programming = report.get("programming")
        discovery = report.get("discovery")
        if isinstance(programming, dict) and programming.get("attempted") is True:
            return "TOUCHED (JTAG programming attempted)"
        if isinstance(discovery, dict) and discovery.get("attempted") is True:
            return (
                "TOUCHED (USB-Blaster queried; JTAG programming not attempted)"
            )
        if report.get("dry_run"):
            return "NOT_TOUCHED (dry-run)"
        if isinstance(programming, dict) and "attempted" in programming:
            return "NOT_TOUCHED (JTAG programming not attempted)"
        if target == quartus_flow.PROGRAM_FLOW:
            return "NOT_TOUCHED (stopped before hardware access)"
        return "NOT_CHECKED"
    return "NOT_APPLICABLE (no board access for this action)"


_QUARTUS_EXECUTION_TARGETS = frozenset({
    "quartus_synth", "quartus_full_compile", "mif_reload",
})


def _missing_quartus_tool(report: dict) -> bool:
    reason = str(report.get("error") or report.get("reason") or "").lower()
    tool = str(report.get("tool") or "").lower()
    return (
        str(report.get("target") or "").lower() in _QUARTUS_EXECUTION_TARGETS
        and (
            bool(tool) and reason.startswith(f"{tool} not found on path")
            or reason.startswith("required intel quartus tools not found on path")
        )
    )


def _quartus_execution_not_started(report: dict) -> bool:
    return (
        _human_result(report) == "FAIL"
        and not report.get("dry_run")
        and str(report.get("target") or "").lower() in _QUARTUS_EXECUTION_TARGETS
        and report.get("returncode") is None
        and _current_detail_path(report) is None
    )


def _failure_precedes_detail_log(report: dict) -> bool:
    return _quartus_execution_not_started(report)


def _human_error(report: dict) -> str:
    reason = str(report.get("error") or report.get("reason") or "unknown failure")
    missing_tool = re.match(
        r"^([^;]+?) not found on PATH(?:;.*)?$", reason, re.IGNORECASE
    )
    if missing_tool:
        return f"{missing_tool.group(1)} was not found on PATH"
    return reason


def _human_failed_at(report: dict) -> str:
    explicit = report.get("failed_at")
    if explicit:
        return str(explicit)

    target = str(report.get("target") or "").lower()
    reason = str(report.get("error") or report.get("reason") or "").lower()
    if target in _QUARTUS_EXECUTION_TARGETS:
        action = {
            "quartus_full_compile": "compilation",
            "quartus_synth": "synthesis",
            "mif_reload": "MIF reload",
        }[target]
        if _quartus_execution_not_started(report):
            if "software image" in reason:
                return f"Software-image preflight - {action} did not start"
            if "materialization" in reason:
                return f"Quartus project preparation - {action} did not start"
            return f"Quartus preflight - {action} did not start"
        if report.get("timed_out") or report.get("returncode") not in (None, 0):
            return "Quartus execution"
        if "timing" in reason:
            return "Quartus timing validation"
        if "required output" in reason or report.get("missing_artifacts"):
            return "Quartus output validation"
        if "memory initialization" in reason:
            return "Quartus memory-initialization validation"
        return "Quartus result validation"
    return _human_target(report, "requested action")


def _human_artifact(report: dict) -> str:
    if _quartus_execution_not_started(report):
        return "NOT_APPLICABLE (Quartus execution did not start)"
    if not report.get("ok", False) and (
        report.get("dry_run") or report.get("error")
    ):
        return "NOT_APPLICABLE (artifact selection failed)"

    selected = report.get("selected_artifact") or report.get("artifact")
    if isinstance(selected, str) and selected:
        return _display_path(selected)
    if isinstance(selected, dict) and selected.get("path"):
        return _display_path(str(selected["path"]))

    sof = report.get("sof")
    if isinstance(sof, dict) and sof.get("path"):
        if report.get("dry_run"):
            state = "planned/not checked"
        elif sof.get("present") and sof.get("sha256"):
            state = "authenticated"
        elif sof.get("present"):
            state = "present/not authenticated"
        else:
            state = "not present"
        return (
            f"SOF={_display_path(str(sof['path']))} ({state})"
        )

    artifacts = report.get("artifacts")
    if not isinstance(artifacts, dict):
        return "NOT_APPLICABLE"

    entries = []
    for name, value in artifacts.items():
        path = value.get("path") if isinstance(value, dict) else value
        if isinstance(path, str) and path:
            entries.append((str(name), value, path))
    if not entries:
        return "NOT_APPLICABLE"

    target = str(report.get("target") or "").lower()
    if target.startswith("software"):
        priorities = ("image_manifest", ".elf", ".hex", ".bin", ".mif")
    elif any(word in target for word in ("full_compile", "mif_reload", "program")):
        priorities = (".sof", "image_manifest", ".rpt")
    elif "synth" in target:
        priorities = (".rpt", "image_manifest")
    else:
        priorities = ("image_manifest", ".sof", ".md", ".json", ".rpt")

    chosen = entries[0]
    for priority in priorities:
        match = next(
            (entry for entry in entries
             if priority in entry[0].lower() or priority in entry[2].lower()),
            None,
        )
        if match:
            chosen = match
            break

    name, value, path = chosen
    if isinstance(value, dict):
        if report.get("dry_run"):
            state = "planned/not checked"
        else:
            state = "present" if value.get("present") else "not present"
    else:
        state = "planned" if report.get("dry_run") else "selected"
    return f"{name}={_display_path(path)} ({state})"


def _human_next(report: dict, details_payload: Optional[dict] = None) -> str:
    state = _human_result(report)
    target = str(report.get("target") or "").lower()
    remediation = report.get("remediation")
    program_remediation = (
        str(remediation)
        if "program" in target and remediation not in (None, "", "none")
        else None
    )
    if state == "FAIL":
        reason = str(report.get("error") or report.get("reason") or "").lower()
        if _missing_quartus_tool(report):
            return "Add Quartus to PATH and rerun the command."
        if "software image" in reason and "not found on path" in reason:
            return "Install/configure the selected RISC-V toolchain and rerun."
        if remediation not in (None, "", "none"):
            return str(remediation)
        if program_remediation:
            return program_remediation
        if _current_detail_path(details_payload or report):
            return "Inspect DETAILS, correct the failure, then rerun this target."
        return "Correct the reported failure, then rerun this target."
    if state == "PLANNED":
        if program_remediation:
            return program_remediation
        return "Run again without -dry_run to execute the planned work."
    if state == "PASS":
        uart = report.get("uart_sanity")
        if (
            "program" in target
            and isinstance(uart, dict)
            and str(uart.get("status", "")).lower() == "not_run"
        ):
            return "Run the separate UART sanity check if required."
        return "No action required."
    if state == "NOT_RUN":
        return "Run the target when its prerequisites are available."
    if state == "NOT_CHECKED":
        return "Run the required check before relying on this result."
    return "No action required for this target."


def _human_output(
    title: str, report: dict, technical_text: str,
    *, details_payload: Optional[dict] = None, include_technical: bool = True,
) -> str:
    state = _human_result(report)
    summary = _summary_lines(
        what=f"{title}: {_HUMAN_OUTCOMES[state]}",
        report=report,
        target=_human_target(report, title),
        hardware=_human_hardware(report),
        artifact=_human_artifact(report),
        next_action=_human_next(report, details_payload),
        details_payload=details_payload,
    )
    if not include_technical:
        return "\n".join(summary)
    technical_lines = [
        line for line in technical_text.splitlines()
        if not _strip_ansi(line).strip().upper().startswith("RESULT:")
    ]
    if not any(line.strip() for line in technical_lines):
        return "\n".join(summary)
    return "\n".join(summary + ["", "Technical details:"] + technical_lines)

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


def _normalize_diagnostic_text(text: str) -> str:
    """Keep emitted diagnostic prose stable across wrapped input sources."""
    normalized = re.sub(r"\s+", " ", text.strip())
    normalized = re.sub(r"\s*;\s*", "; ", normalized)
    return _MODELSIM_PATH_REASON_RE.sub(_MODELSIM_PATH_REASON, normalized)


def _normalize_diagnostic_output(text: str) -> str:
    """Normalize known diagnostics before logs and summaries consume them."""
    return "\n".join(
        _normalize_diagnostic_text(line) if line.strip() else ""
        for line in text.splitlines()
    ) + ("\n" if text.endswith(("\n", "\r")) else "")


def _file_uri(path: Path) -> str:
    resolved = path.resolve()
    as_posix = resolved.as_posix()
    if resolved.drive:
        # file:///C:/Users/...
        return "file:///" + quote(as_posix, safe="/:")
    return resolved.as_uri()


def _builder_log_dir() -> Path:
    path = REPO_ROOT / "workdir" / "builder-logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_builder_log(stem: str, body: str) -> dict:
    """Write a human-readable builder run log under workdir/builder-logs/."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log_dir = _builder_log_dir()
    stamped = log_dir / f"{stem}_{stamp}.log"
    latest = log_dir / f"{stem}_latest.log"
    stamped.write_text(body, encoding="utf-8")
    latest.write_text(body, encoding="utf-8")
    return {
        # Prefer the stable latest path in human output; keep stamped for history.
        "log_path": _repo_relative(latest),
        "log_latest": _repo_relative(latest),
        "log_stamped": _repo_relative(stamped),
        "log_uri": _file_uri(latest),
    }


def _display_path(path_text: str) -> str:
    """Prefer repo-relative paths in logs and summaries."""
    if not path_text:
        return path_text
    normalized = path_text.replace("\\", "/")
    try:
        path = Path(path_text)
        if path.is_absolute():
            return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except (OSError, ValueError):
        pass
    repo_posix = REPO_ROOT.resolve().as_posix()
    if normalized.lower().startswith(repo_posix.lower() + "/"):
        return normalized[len(repo_posix) + 1 :]
    return Path(normalized).name if "/" in normalized and normalized.endswith(
        (".sv", ".svh", ".EXE", ".exe")
    ) else path_text


def _format_command_for_log(command: List[str]) -> str:
    if not command:
        return "(empty)"
    tool = _format_command_label(command)
    args: List[str] = []
    for item in command[1:]:
        text = str(item)
        if text.startswith("+incdir+"):
            args.append("+incdir+" + _display_path(text[len("+incdir+"):]))
        elif text.startswith("-"):
            args.append(text)
        elif "\\" in text or "/" in text:
            args.append(_display_path(text))
        else:
            args.append(text)
    # Keep long file lists compact in the log header.
    if len(args) > 8:
        shown = " ".join(args[:4])
        return f"{tool} {shown} ... (+{len(args) - 4} args)"
    return tool if not args else f"{tool} {' '.join(args)}"


def _extract_sim_errors(output: str, limit: int = 20) -> List[str]:
    """Pull the most actionable ModelSim/vlog lines from a transcript."""
    if not output:
        return []
    lines = output.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    matched: List[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip().lstrip("#").strip()
        if not stripped:
            continue
        if _SIM_ERROR_RE.search(stripped):
            matched.append(stripped)
            if index + 1 < len(lines):
                nxt = lines[index + 1].strip().lstrip("#").strip()
                if nxt and (
                    nxt.startswith("**")
                    or ": " in nxt
                    or nxt.endswith(".sv")
                ):
                    if nxt not in matched:
                        matched.append(nxt)
    if matched:
        return matched[:limit]
    nonempty = [line.strip() for line in lines if line.strip()]
    return nonempty[-min(limit, 12) :]


def _extract_tb_summary_lines(output: str) -> List[str]:
    """Keep testbench summary markers visible in human/regression output."""
    if not output:
        return []
    summaries: List[str] = []
    for line in output.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        stripped = line.strip().lstrip("#").strip()
        if not stripped:
            continue
        lower = stripped.lower()
        if (
            "tb summary:" in lower
            or lower.startswith("uart application-input evidence:")
            or lower.startswith("hello-name input evidence:")
        ):
            summaries.append(stripped)
    return summaries


def _format_command_label(command: List[str]) -> str:
    if not command:
        return "(empty)"
    # Normalize Windows separators so Linux CI still shows just the tool name.
    return Path(str(command[0]).replace("\\", "/")).name


def _shorten_log_line(line: str) -> str:
    """Rewrite absolute repo paths to repo-relative form inside log bodies."""
    if not line:
        return line
    repo = str(REPO_ROOT.resolve())
    variants = sorted(
        {repo, repo.replace("\\", "/"), repo.replace("/", "\\")},
        key=len,
        reverse=True,
    )
    updated = line
    for variant in variants:
        if variant and variant in updated:
            updated = updated.replace(variant + "\\", "")
            updated = updated.replace(variant + "/", "")
            updated = updated.replace(variant, "")
    return updated.replace("\\", "/")


def _command_transcript(stem: str, workdir: str, commands: List[dict]) -> str:
    parts = [
        f"FROG builder {stem} log",
        f"workdir: {_display_path(workdir) if workdir else '(none)'}",
        "",
    ]
    for index, result in enumerate(commands, start=1):
        command = result.get("command") or []
        label = _format_command_label(command)
        status = "PASS" if result.get("ok") else "FAIL"
        parts.append(f"[{index}] {label}: {status} (returncode={result.get('returncode')})")
        parts.append(f"    {_format_command_for_log(command)}")
        output = (result.get("output") or "").replace("\r\n", "\n").replace("\r", "\n")
        if not output.strip():
            parts.append("    (no output)")
        else:
            for line in output.strip().splitlines():
                cleaned = line.rstrip()
                if cleaned.startswith("# "):
                    cleaned = cleaned[2:]
                elif cleaned.startswith("#"):
                    cleaned = cleaned[1:].lstrip()
                parts.append("    " + _shorten_log_line(cleaned))
        parts.append("")
    combined = "\n".join((result.get("output") or "") for result in commands)
    summaries = _extract_tb_summary_lines(combined)
    if summaries:
        parts.append("TB summary:")
        parts.extend(f"  {line}" for line in summaries)
        parts.append("")
    ok = all(result.get("ok") for result in commands) if commands else True
    error_lines = [] if ok else _extract_sim_errors(combined)
    if error_lines:
        parts.append("Extracted errors:")
        parts.extend(f"  {line}" for line in error_lines)
        parts.append("")
    return "\n".join(parts) + "\n"


def _attach_sim_log(report: dict, stem: str) -> None:
    """Write a builder-logs transcript for simulator-backed reports."""
    commands = report.get("commands") or []
    if not commands:
        return
    combined = "\n".join((item.get("output") or "") for item in commands)
    report["tb_summary_lines"] = _extract_tb_summary_lines(
        report.get("sim_tail") or combined
    )
    header = [
        f"action: {stem}",
        f"result: {report.get('result')}",
        f"reason: {report.get('reason') or ''}",
        "",
    ]
    body = "\n".join(header) + _command_transcript(
        stem, report.get("workdir") or "", commands
    )
    report.update(_write_builder_log(stem, body))
    if not report.get("ok"):
        report["error_lines"] = _extract_sim_errors(combined)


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
           "Validate checked-in builder-owned configuration and generated contracts."),
    Target("memory_map_check", "config-qa", "hosted", "implemented",
           "Validate the canonical memory map and checked-in generated consumers."),
    Target("memory_map_generate", "config-qa", "hosted", "implemented",
           "Regenerate declared RTL, C, and linker memory-map consumers."),
    Target("rtl_compile", "rtl-compile", "hosted", "implemented",
           "Run bootstrap RTL package and macro static checks."),
    Target("rv32i_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run directed RV32I arith/branch/jump/load-store smoke via ModelSim."),
    Target("mmio_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run the directed MMIO register component smoke via ModelSim."),
    Target("csr_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run directed machine CSR, illegal-trap, and mret checks."),
    Target("ps2_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run PS/2 frame, FIFO, MMIO, and error coverage via ModelSim."),
    Target("vga_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run VGA text/font memory, pixel, and timing smoke via ModelSim."),
    Target("uart_host_smoke", "dv-smoke", "self-hosted", "implemented",
           "Run directed UART host/control packet monitor/checker coverage via ModelSim."),
    Target("dv_compile", "dv-compile", "self-hosted", "implemented",
           "Validate the structured CPU TB; optionally compile it with ModelSim."),
    Target("software_image", "software-image", "hosted", "implemented",
           "Build deterministic freestanding RISC-V software-image artifacts."),
    Target("software_image_sim", "software-image-sim", "self-hosted", "implemented",
           "Run a software image through an executable SoC integration test."),
    Target("rv32i_conformance", "simulation", "self-hosted", "implemented",
           "Run matrix-traceable focused RV32I conformance programs."),
    Target("regression", "regression", "self-hosted", "implemented",
           "Run manifest-selected level0, level1, or level2 CPU tests and collect logs."),
    Target("isa_coverage_report", "report", "hosted-later", "planned",
           "Create ISA and coverage reports from checked-in manifests/logs."),
    Target("quartus_synth", "fpga", "self-hosted", "implemented",
           "Materialize and run Quartus analysis/synthesis through the builder."),
    Target("quartus_full_compile", "fpga", "self-hosted", "implemented",
           "Materialize and run the complete Quartus compile flow."),
    Target("mif_reload", "fpga", "self-hosted", "implemented",
           "Update a compatible full-compile database and assemble a refreshed SOF."),
    Target("safe_program", "fpga", "self-hosted", "implemented",
           "Program only an authenticated builder-declared DE10-Lite SOF."),
    Target("stats_collection", "stats", "hosted", "implemented",
           "Collect builder and regression results into CI statistics artifacts."),
    Target("wiki_generation", "wiki", "hosted", "implemented",
           "Run wiki generation and consistency checks."),
]

CONFIG_REQUIREMENTS = {
    "cfg/ci/dv_regressions.json": [
        '"label": "csr-trap-smoke"',
        '"schema": "frog.dv_regressions.v1"',
        '"level0"',
        '"level1"',
        '"level2"',
        '"label": "cpu-rv32i-conformance-level0"',
        '"label": "cpu-rv32i-conformance-level1"',
        '"label": "cpu-rv32i-conformance-level2"',
        '"label": "cpu-rv32i-smoke"',
        '"label": "mmio-register-smoke"',
        '"label": "illegal-trap-runtime-soc-software"',
        '"label": "ps2-keyboard-smoke"',
        '"label": "uart-host-smoke"',
        '"label": "vga-display-smoke"',
        '"label": "cpu-dv-compile"',
        '"label": "mmio-basic-soc-software"',
        '"label": "vga-pixel-soc-software"',
        '"label": "console-demo-soc-software"',
        '"label": "uart-application-input-soc-software"',
        '"required_log_markers"',
        '"output_root": "workdir/regression"',
    ],
    "cfg/ci/stats_collection.json": [
        '"schema": "frog.ci_stats_config.v1"',
        '"output_root": "workdir/reports/ci-stats"',
        '"retention_days": 14',
        '"category": "regression"',
        '"runner": "self-hosted"',
        '"mode": "dry-run-contract"',
        '"label": "cpu-level2-regression-contract"',
    ],
    "cfg/ip.yaml": [
        "version:",
        "status:",
        "ownership:",
        "ip:",
        "ci_selectors:",
        "artifact_policy:",
    ],
    "src/fpga/rv_cpu/de10_lite/build.yaml": [
        "schema: frog.fpga_board.v1",
        "flows:",
        "quartus_synth:",
        "tool: quartus_map",
        "quartus_full_compile:",
        "tool: quartus_sh",
        "mif_reload:",
        "tool: quartus_cdb",
        "assembler: quartus_asm",
        "safe_program:",
        "tool: quartus_pgm",
        "artifact_flows: [mif_reload, quartus_full_compile]",
        "runner: self-hosted",
        "frog_cpu_de10_lite.map.rpt",
        "frog_cpu_de10_lite.fit.rpt",
        "frog_cpu_de10_lite.sta.rpt",
        "frog_cpu_de10_lite.sof",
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
        "RV_FUNCT3_ADD_SUB",
        "FROG_IMEM_BASE_ADDR",
        "FROG_DMEM_BASE_ADDR",
        "FROG_MMIO_BASE_ADDR",
        "FROG_VGA_TEXT_BASE_ADDR",
        "FROG_VGA_FONT_BASE_ADDR",
        "FROG_VGA_H_TOTAL",
        "vga_color_from_index",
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
        "t_dec_ctrl",
        "t_exe_payload",
        "t_exe_ctrl",
        "t_execute_result",
        "t_ma_ctrl",
        "t_wb_ctrl",
        "t_wb2rf_req",
        "t_core2mem_req",
        "t_core2mem_resp",
        "t_mmio_req",
        "t_mmio_resp",
        "t_reg_writeback",
        "t_host_mem_req",
        "t_host_mem_resp",
        "t_retire",
        "t_mem_region",
        "t_mem_word_req",
        "t_ps2_fifo_entry",
        "t_mmio_ps2_status",
        "MMIO_PS2_STATUS_RD_MASK",
        "MEM_BYTE_EN_WORD",
        "RV_FUNCT3_MEM_HALF_U",
        "mem_addr_in_region",
        "mem_region_from_addr",
        "mem_word_index",
        "mmio_access_from_req",
        "mmio_merge_word",
        "mmio_read_data_from_word",
        "endpackage",
    ],
    "src/rtl/rv_cpu/rv_regfile.sv": [
        "module rv_regfile",
        "rv_pkg::",
        "t_wb2rf_req",
        "DFF_MEM_RST",
        "FROG_ASSERT",
        "regfile_x0_zero",
        "bypass_rs1_Q102H",
    ],
    "src/rtl/rv_cpu/rv_ctrl.sv": [
        "module rv_ctrl",
        "rv_pkg::",
        "t_dec_ctrl",
        "OPCODE_R_OP",
        "OPCODE_I_OP",
        "OPCODE_LUI",
        "OPCODE_AUIPC",
        "CTRL_CLASS_ALU",
        "RV_FUNCT3_BEQ",
        "RV_FUNCT3_BLT",
        "t_if_ctrl",
        "t_exe_ctrl",
        "t_ma_ctrl",
        "t_wb_ctrl",
        "branch_taken_Q102H",
        "flush_Q101H",
        "load_use_hazard_Q102H",
        "retire_valid_Q104H",
        "OPCODE_LOAD",
        "OPCODE_STORE",
        "OPCODE_JAL",
        "OPCODE_JALR",
        "CTRL_CLASS_LOAD",
        "CTRL_CLASS_STORE",
        "CTRL_CLASS_JUMP",
        "WB_SEL_PC_PLUS4",
        "MEM_CMD_READ",
        "MEM_CMD_WRITE",
        "dmem_byte_en_Q103H",
        "dmem_sign_ext_Q103H",
        "DFF_RST_EN",
    ],
    "src/rtl/rv_cpu/rv_csr.sv": [
        "module rv_csr",
        "rv_pkg::",
        "t_csr_req",
        "t_csr_trap_req",
        "t_csr_resp",
        "CSR_MCAUSE_ILLEGAL_INSTRUCTION",
        "CSR_MCOUNTINHIBIT_WR_MASK",
        "CSR_STATE_RESET_VALUE",
        "DFF_RST_VAL",
        "csr_redirect_target_aligned",
    ],
    "src/rtl/rv_cpu/rv_if.sv": [
        "module rv_if",
        "rv_pkg::",
        "t_if_ctrl",
        "RV_RESET_PC",
        "imem_word_addr_Q100H",
        "instruction_valid_Q101H",
        "DFF_RST_VAL",
    ],
    "src/rtl/rv_cpu/rv_dec.sv": [
        "module rv_dec",
        "rv_pkg::",
        "rv_regfile",
        "IMM_I_TYPE",
        "IMM_B_TYPE",
        "IMM_J_TYPE",
        "IMM_S_TYPE",
        "pc_Q102H",
        "imm_Q102H",
        "DFF_RST",
    ],
    "src/rtl/rv_cpu/rv_exe.sv": [
        "module rv_exe",
        "rv_pkg::",
        "t_exe_ctrl",
        "ALU_ADD",
        "BRANCH_BEQ",
        "is_jalr_Q102H",
        "branch_target_Q102H",
        "alu_out_Q103H",
        "DFF_RST",
        "fwd_rs1_data_Q102H",
        "fwd_rs2_data_Q102H",
    ],
    "src/rtl/rv_cpu/rv_ma.sv": [
        "module rv_ma",
        "rv_pkg::",
        "t_ma_ctrl",
        "t_core2mem_req",
        "WB_SEL_ALU",
        "WB_SEL_PC_PLUS4",
        "WB_SEL_CSR",
        "core2dmem_req_Q103H",
        "pre_wb_data_Q104H",
        "wb_data_Q103H",
        "DFF_RST_EN",
    ],
    "src/rtl/rv_cpu/rv_wb.sv": [
        "module rv_wb",
        "rv_pkg::",
        "t_wb_ctrl",
        "t_wb2rf_req",
        "t_retire",
        "WB_SEL_MEM",
        "pre_wb_data_Q104H",
        "RV_REG_ZERO",
        "wb_no_x0_write",
        "retire_valid_Q104H",
    ],
    "src/rtl/rv_cpu/rv_imem.sv": [
        "module rv_imem",
        "rv_pkg::",
        "t_mem_word_req",
        "FROG_IMEM_SIZE_WORDS",
        "imem_instruction_Q101H",
        "rd_word_Q104H",
    ],
    "src/rtl/rv_cpu/rv_dmem_ram.sv": [
        "module rv_dmem_ram",
        "rv_pkg::",
        "t_mem_word_req",
        "FROG_DMEM_SIZE_WORDS",
        "lane_wr_en",
        "rd_word_Q104H",
    ],
    "src/rtl/rv_cpu/rv_mmio.sv": [
        "module rv_mmio",
        "rv_pkg::",
        "t_mem_word_req",
        "t_mmio_regs",
        "t_fpga_inputs",
        "t_fpga_outputs",
        "t_vga_status",
        "MMIO_VGA_STATUS_OFFSET",
        "MMIO_PS2_DATA_OFFSET",
        "MMIO_STATUS_OFFSET",
        "t_uart_application_input_req",
        "t_mmio_ps2_pulses",
        "ps2_pop",
        "MMIO_REGS_RESET_VALUE",
        "mmio_merge_word",
        "DFF_RST_VAL",
    ],
    "src/rtl/ps2_keyboard/ps2_keyboard_rx.sv": [
        "module ps2_keyboard_rx",
        "ps2_clk_meta_Q1H",
        "ps2_clk_falling",
        "scan_code_valid",
        "parity_error",
        "frame_error",
        "DFF_RST",
    ],
    "src/rtl/ps2_keyboard/ps2_keyboard.sv": [
        "module ps2_keyboard",
        "ps2_keyboard_rx",
        "t_ps2_fifo_entry",
        "PS2_FIFO_DEPTH",
        "overflow_seen",
        "DFF_MEM_RST",
    ],
    "src/rtl/rv_cpu/rv_ls.sv": [
        "module rv_ls",
        "rv_pkg::",
        "t_core2mem_req",
        "t_core2mem_resp",
        "t_mem_region",
        "t_mem_word_req",
        "mem_region_from_addr",
        "mmio_access_from_req",
        "mmio_read_data_from_word",
        "MEM_REGION_MMIO",
        "MEM_REGION_VGA_TEXT",
        "DFF_RST_EN",
    ],
    "src/rtl/rv_cpu/rv_memory_subsystem.sv": [
        "module rv_memory_subsystem",
        "rv_pkg::",
        "rv_ls",
        "rv_imem",
        "rv_dmem_ram",
        "rv_mmio",
        "rv_vga_subsystem",
        "ps2_keyboard",
        "uart_application_input",
        "t_host_mem_req",
        "t_host_mem_resp",
        "HOST_MEM_STATUS_DONE",
        "mem_no_shared_host_port_collision",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_ram.sv": [
        "module rv_vga_text_ram",
        "FROG_VGA_TEXT_SIZE_BYTES",
        "cpu_lane_wr_en_Q103H",
        "pixel_char_code",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_mem_wrap.sv": [
        "module rv_vga_text_mem_wrap",
        "rv_vga_text_ram",
        "t_mem_word_req",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_ram.sv": [
        "module rv_vga_font_ram",
        "FROG_VGA_FONT_SIZE_BYTES",
        "cpu_lane_wr_en_Q103H",
        "pixel_font_row",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_mem_wrap.sv": [
        "module rv_vga_font_mem_wrap",
        "rv_vga_font_ram",
        "t_mem_word_req",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_sync_gen.sv": [
        "module rv_vga_sync_gen",
        "FROG_VGA_H_TOTAL",
        "FROG_VGA_V_TOTAL",
        "sync_status",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_graphics_engine.sv": [
        "module rv_graphics_engine",
        "text_byte_addr",
        "font_byte_addr",
        "vga_color_from_index",
    ],
    "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_subsystem.sv": [
        "module rv_vga_subsystem",
        "rv_vga_text_mem_wrap",
        "rv_vga_font_mem_wrap",
        "rv_vga_sync_gen",
        "rv_graphics_engine",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_pkg.sv": [
        "package uart_ctrl_pkg;",
        "UART_CTRL_REQ_SOF",
        "UART_CTRL_CMD_PING",
        "UART_CTRL_CMD_HALT",
        "UART_CTRL_STATUS_CRC_ERROR",
        "t_uart_ctrl_cmd",
        "t_uart_ctrl_host_req",
        "uart_ctrl_crc16_byte",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_rx.sv": [
        "module uart_ctrl_rx",
        "CLKS_PER_BIT",
        "UART_CTRL_RX_START",
        "rx_frame_error",
        "DFF_RST_VAL",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_tx.sv": [
        "module uart_ctrl_tx",
        "CLKS_PER_BIT",
        "UART_CTRL_TX_START",
        "tx_ready",
        "DFF_RST_VAL",
    ],
    "src/rtl/uart_ctrl/uart_application_input.sv": [
        "module uart_application_input",
        "UART_APPLICATION_INPUT_FIFO_DEPTH",
        "t_uart_application_input_status",
        "host_req_valid",
        "UART_CTRL_STATUS_BUSY",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_packet_rx.sv": [
        "module uart_ctrl_packet_rx",
        "UART_CTRL_PACKET_BYTES",
        "UART_CTRL_STATUS_CRC_ERROR",
        "crc_error_count",
        "frame_error_count",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_packet_tx.sv": [
        "module uart_ctrl_packet_tx",
        "UART_CTRL_RESP_SOF",
        "uart_ctrl_crc16_byte",
        "u_uart_ctrl_tx",
    ],
    "src/rtl/uart_ctrl/uart_ctrl.sv": [
        "module uart_ctrl",
        "t_uart_ctrl_mmio_req",
        "t_uart_ctrl_host_req",
        "UART_CTRL_CMD_PING",
        "uart_mmio_req_stable",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_cr_mmio.sv": [
        "module uart_ctrl_cr_mmio",
        "UART_CTRL_REG_SWITCHES",
        "UART_CTRL_STATUS_READ_ONLY_WRITE",
        "crc_error_count",
    ],
    "src/rtl/uart_ctrl/uart_ctrl_standalone.sv": [
        "module uart_ctrl_standalone",
        "u_uart_ctrl",
        "u_uart_ctrl_cr_mmio",
    ],
    "src/rtl/rv_cpu/rv_uart_host_ctrl.sv": [
        "module rv_uart_host_ctrl",
        "t_uart_ctrl_host_req",
        "t_host_mem_req",
        "UART_CTRL_CMD_RESET_PC",
        "host_ctrl_memory_request_completes_on_accept",
    ],
    "src/rtl/rv_cpu/rv_cpu.sv": [
        "module rv_cpu",
        "rv_pkg::",
        "rv_if",
        "rv_ctrl",
        "rv_dec",
        "rv_exe",
        "rv_ma",
        "rv_wb",
        "core2dmem_ready_Q103H",
        "retire_Q104H",
        "retire_valid_Q104H",
    ],
}

def _evaluate_sv_int_parameters(text: str) -> Dict[str, int]:
    """Evaluate the small integer-constant subset used by RTL geometry."""
    parameters: Dict[str, int] = {}

    def evaluate(node: ast.AST) -> int:
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.Name) and node.id in parameters:
            return parameters[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.FloorDiv):
                if right == 0:
                    raise ValueError("division by zero")
                return left // right
            if isinstance(node.op, ast.Mod):
                if right == 0:
                    raise ValueError("modulo by zero")
                return left % right
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "clog2"
            and len(node.args) == 1
        ):
            value = evaluate(node.args[0])
            if value <= 0:
                raise ValueError("$clog2 argument must be positive")
            return (value - 1).bit_length()
        raise ValueError(f"unsupported constant expression {ast.dump(node)}")

    parameter_pattern = re.compile(
        r"(?m)^\s*parameter\s+int\s+(\w+)\s*=\s*([^;]+);"
    )
    for match in parameter_pattern.finditer(text):
        name, expression = match.groups()
        expression = re.sub(
            r"\b\d+'h([0-9a-fA-F_]+)",
            lambda item: "0x" + item.group(1).replace("_", ""),
            expression,
        )
        expression = re.sub(r"\s+", " ", expression)
        expression = expression.replace("$clog2", "clog2").replace("/", "//")
        try:
            parameters[name] = evaluate(ast.parse(expression, mode="eval").body)
        except (SyntaxError, ValueError) as error:
            raise ValueError(f"{name}: {error}") from error
    return parameters


def _memory_geometry_semantic_errors(package_text: str, ps2_text: str) -> List[str]:
    """Return semantic storage-geometry errors that marker checks cannot detect."""
    try:
        parameters = _evaluate_sv_int_parameters(package_text)
    except ValueError as error:
        return [f"could not evaluate rv_pkg geometry: {error}"]

    errors: List[str] = []

    def require_positive(name: str) -> int:
        value = parameters.get(name)
        if value is None:
            errors.append(f"{name} is not an evaluable int parameter")
            return 0
        if value <= 0:
            errors.append(f"{name} must be positive (got {value})")
        return value

    def require_power_of_two(name: str, value: int) -> None:
        if value > 0 and value & (value - 1):
            errors.append(f"{name} must be a power of two for sliced indexing (got {value})")

    def require_clog2(width_name: str, depth_name: str, depth: int) -> None:
        width = parameters.get(width_name)
        expected = (depth - 1).bit_length() if depth > 0 else None
        if width is None:
            errors.append(f"{width_name} is not an evaluable int parameter")
        elif expected is not None and width != expected:
            errors.append(
                f"{width_name} must equal $clog2({depth_name}) ({expected}, got {width})"
            )

    reg_depth = require_positive("RV_REG_COUNT")
    imem_bytes = require_positive("FROG_IMEM_SIZE_BYTES")
    dmem_bytes = require_positive("FROG_DMEM_SIZE_BYTES")
    text_bytes = require_positive("FROG_VGA_TEXT_SIZE_BYTES")
    font_bytes = require_positive("FROG_VGA_FONT_SIZE_BYTES")
    ps2_depth = require_positive("PS2_FIFO_DEPTH")

    for name, value in (
        ("RV_REG_COUNT", reg_depth),
        ("FROG_IMEM_SIZE_BYTES", imem_bytes),
        ("FROG_DMEM_SIZE_BYTES", dmem_bytes),
        ("FROG_VGA_TEXT_SIZE_BYTES", text_bytes),
        ("FROG_VGA_FONT_SIZE_BYTES", font_bytes),
    ):
        require_power_of_two(name, value)

    for name, byte_depth, word_name in (
        ("FROG_IMEM_SIZE_BYTES", imem_bytes, "FROG_IMEM_SIZE_WORDS"),
        ("FROG_DMEM_SIZE_BYTES", dmem_bytes, "FROG_DMEM_SIZE_WORDS"),
        ("FROG_VGA_TEXT_SIZE_BYTES", text_bytes, "FROG_VGA_TEXT_SIZE_WORDS"),
        ("FROG_VGA_FONT_SIZE_BYTES", font_bytes, "FROG_VGA_FONT_SIZE_WORDS"),
    ):
        if byte_depth % 4:
            errors.append(f"{name} must be divisible by four for 32-bit word access")
            continue
        if parameters.get(word_name) != byte_depth // 4:
            errors.append(
                f"{word_name} must equal {name} / 4 ({byte_depth // 4}, got {parameters.get(word_name)})"
            )

    require_clog2("RV_REG_IDX_W", "RV_REG_COUNT", reg_depth)
    require_clog2("FROG_IMEM_WORD_IDX_W", "FROG_IMEM_SIZE_WORDS",
                  parameters.get("FROG_IMEM_SIZE_WORDS", 0))
    require_clog2("FROG_DMEM_WORD_IDX_W", "FROG_DMEM_SIZE_WORDS",
                  parameters.get("FROG_DMEM_SIZE_WORDS", 0))
    require_clog2("FROG_VGA_BYTE_IDX_W", "FROG_VGA_TEXT_SIZE_BYTES", text_bytes)
    require_clog2("FROG_VGA_WORD_IDX_W", "FROG_VGA_TEXT_SIZE_WORDS",
                  parameters.get("FROG_VGA_TEXT_SIZE_WORDS", 0))
    if text_bytes != font_bytes:
        errors.append(
            "FROG_VGA_TEXT_SIZE_BYTES and FROG_VGA_FONT_SIZE_BYTES must match "
            "because they share VGA address widths"
        )

    pointer_match = re.search(
        r"localparam\s+int\s+FIFO_PTR_W\s*=\s*\$clog2\(rv_pkg::PS2_FIFO_DEPTH\)\s*;",
        ps2_text,
    )
    if not pointer_match:
        errors.append("FIFO_PTR_W must derive from $clog2(rv_pkg::PS2_FIFO_DEPTH)")
    elif ps2_depth > 0 and (ps2_depth - 1).bit_length() <= 0:
        errors.append("PS2 FIFO pointer width must be positive")

    count_widths = {
        signal: int(msb) + 1
        for msb, signal in re.findall(
            r"logic\s+\[(\d+)\s*:\s*0\]\s+(fifo_count|next_fifo_count)\s*;",
            ps2_text,
        )
    }
    if set(count_widths) != {"fifo_count", "next_fifo_count"}:
        errors.append("PS2 FIFO count state must declare fifo_count and next_fifo_count widths")
    elif len(set(count_widths.values())) != 1:
        errors.append("PS2 FIFO count state widths must match")
    else:
        count_width = count_widths["fifo_count"]
        max_count = (1 << count_width) - 1
        if ps2_depth > max_count:
            errors.append(
                f"PS2_FIFO_DEPTH must fit the {count_width}-bit fifo_count range "
                f"(maximum {max_count}, got {ps2_depth})"
            )

    return errors


def _memory_geometry_checks() -> List[dict]:
    """Validate declared storage sizes, index widths, and address slices."""
    contracts = {
        "rv_pkg geometry": (
            "src/rtl/rv_cpu/rv_pkg.sv",
            [
                "RV_REG_IDX_W=$clog2(RV_REG_COUNT)",
                "FROG_IMEM_SIZE_WORDS=FROG_IMEM_SIZE_BYTES/4",
                "FROG_DMEM_SIZE_WORDS=FROG_DMEM_SIZE_BYTES/4",
                "FROG_IMEM_WORD_IDX_W=$clog2(FROG_IMEM_SIZE_WORDS)",
                "FROG_DMEM_WORD_IDX_W=$clog2(FROG_DMEM_SIZE_WORDS)",
                "FROG_VGA_TEXT_SIZE_WORDS=FROG_VGA_TEXT_SIZE_BYTES/4",
                "FROG_VGA_FONT_SIZE_WORDS=FROG_VGA_FONT_SIZE_BYTES/4",
                "FROG_VGA_BYTE_IDX_W=$clog2(FROG_VGA_TEXT_SIZE_BYTES)",
                "FROG_VGA_WORD_IDX_W=$clog2(FROG_VGA_TEXT_SIZE_WORDS)",
            ],
        ),
        "IMEM geometry": (
            "src/rtl/rv_cpu/rv_imem.sv",
            [
                "imem_rf[0:rv_pkg::FROG_IMEM_SIZE_WORDS-1]",
                "imem_word_addr_Q100H[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0]",
                "req_Q103H.word_idx[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0]",
            ],
        ),
        "DMEM geometry": (
            "src/rtl/rv_cpu/rv_dmem_ram.sv",
            [
                "dmem_rf[0:rv_pkg::FROG_DMEM_SIZE_WORDS-1]",
                "req_Q103H.word_idx[rv_pkg::FROG_DMEM_WORD_IDX_W-1:0]",
            ],
        ),
        "VGA text geometry": (
            "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_ram.sv",
            ["text_mem[0:rv_pkg::FROG_VGA_TEXT_SIZE_BYTES-1]"],
        ),
        "VGA font geometry": (
            "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_ram.sv",
            ["font_mem[0:rv_pkg::FROG_VGA_FONT_SIZE_BYTES-1]"],
        ),
        "VGA word slicing": (
            "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_mem_wrap.sv",
            ["req_Q103H.word_idx[rv_pkg::FROG_VGA_WORD_IDX_W-1:0]"],
        ),
        "VGA font word slicing": (
            "src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_mem_wrap.sv",
            ["req_Q103H.word_idx[rv_pkg::FROG_VGA_WORD_IDX_W-1:0]"],
        ),
        "register-file geometry": (
            "src/rtl/rv_cpu/rv_regfile.sv",
            [
                "rf[0:rv_pkg::RV_REG_COUNT-1]",
                "next_rf_Q104H[0:rv_pkg::RV_REG_COUNT-1]",
                "rf[rs1_addr_Q102H]",
                "rf[rs2_addr_Q102H]",
            ],
        ),
        "PS/2 FIFO geometry": (
            "src/rtl/ps2_keyboard/ps2_keyboard.sv",
            [
                "FIFO_PTR_W=$clog2(rv_pkg::PS2_FIFO_DEPTH)",
                "fifo_mem[0:rv_pkg::PS2_FIFO_DEPTH-1]",
                "next_fifo_mem[0:rv_pkg::PS2_FIFO_DEPTH-1]",
                "logic[3:0]fifo_count",
                "logic[3:0]next_fifo_count",
                "fifo_mem[read_ptr]",
                "next_fifo_mem[write_ptr]",
            ],
        ),
    }
    checks = []
    for label, (relative_path, fragments) in contracts.items():
        path = REPO_ROOT / relative_path
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        normalized = re.sub(r"\s+", "", text)
        missing = [fragment for fragment in fragments if fragment not in normalized]
        checks.append({
            "path": f"memory geometry: {label} ({relative_path})",
            "ok": not missing,
            "missing": missing,
            "notes": [
                "depth, index width, and address-slice contract checked"
            ],
        })
    package_text = (REPO_ROOT / "src/rtl/rv_cpu/rv_pkg.sv").read_text(encoding="utf-8")
    ps2_text = (REPO_ROOT / "src/rtl/ps2_keyboard/ps2_keyboard.sv").read_text(encoding="utf-8")
    semantic_errors = _memory_geometry_semantic_errors(package_text, ps2_text)
    checks.append({
        "path": "memory geometry semantics (rv_pkg.sv, ps2_keyboard.sv)",
        "ok": not semantic_errors,
        "missing": semantic_errors,
        "notes": [
            "configured depths, $clog2 widths, byte/word ratios, and sliced-index assumptions checked"
        ],
    })
    return checks

def _demo_software_image_selector(selector: str, program_source: str) -> dict:
    return {
        "manifest": f"src/sw/assets/software_images/{selector}.manifest.json",
        "required_files": [
            program_source,
            f"src/dv/rv_cpu/tests/{selector}.software-test.json",
        ],
        "manifest_markers": [
            '"schema": "frog.software_image.v1"',
            f'"selector": "{selector}"',
            '"entry": "_start"',
            '"expected_signature"',
            f'"{program_source}"',
            '"vga_text_mif"',
            '"vga_font_mif"',
        ],
    }


def _illegal_trap_software_image_selector() -> dict:
    return {
        "manifest": "src/sw/assets/software_images/illegal-trap-runtime.manifest.json",
        "required_files": [
            "src/sw/crt0.S",
            "src/sw/runtime/runtime.c",
            "src/sw/runtime/trap_runtime.c",
            "src/sw/runtime/trap_entry.S",
            "src/sw/runtime/illegal_trap_runtime.c",
            "src/sw/include/frog/csr.h",
            "src/sw/include/frog/mmio.h",
            "src/dv/rv_cpu/tests/illegal-trap-runtime.software-test.json",
        ],
        "manifest_markers": [
            '"schema": "frog.software_image.v1"',
            '"selector": "illegal-trap-runtime"',
            '"architecture": "rv32i_zicsr"',
            '"src/sw/runtime/trap_entry.S"',
            '"src/sw/runtime/illegal_trap_runtime.c"',
            '"expected_signature"',
            '"vga_text_mif"',
            '"vga_font_mif"',
        ],
    }


SOFTWARE_IMAGE_SELECTORS = {
    "c-smoke": {
        "manifest": "src/sw/assets/software_images/c-smoke.manifest.json",
        "required_files": [
            "src/sw/crt0.S",
            "src/sw/runtime/c_smoke.c",
            "src/sw/runtime/mmio_api_smoke.c",
            "src/sw/runtime/runtime.c",
            "src/sw/runtime/console_io.c",
            "src/sw/runtime/stdio.c",
            "src/sw/runtime/stdio_smoke.c",
            "src/sw/runtime/console_io_smoke.c",
            "src/sw/include/frog/console_io.h",
            "src/sw/include/frog/stdio.h",
            "src/sw/include/frog/keyboard_input.h",
            "src/sw/include/frog/mmio.h",
            "src/sw/include/frog/vga_text.h",
            "src/sw/include/frog/vga_font.h",
            "src/sw/assets/frog_vga_text_seed.c",
            "src/sw/assets/frog_font_cp437.c",
            "src/sw/frog.ld",
            "src/dv/rv_cpu/tests/c-smoke.software-test.json",
            "cfg/memory_map.yaml",
        ],
        "manifest_markers": [
            '"schema": "frog.software_image.v1"',
            '"selector": "c-smoke"',
            '"entry": "_start"',
            '".vga_text"',
            '".vga_font"',
            '"expected_signature"',
            '"src/sw/runtime/mmio_api_smoke.c"',
            '"src/sw/runtime/console_io.c"',
            '"src/sw/runtime/stdio.c"',
            '"src/sw/runtime/stdio_smoke.c"',
            '"src/sw/runtime/console_io_smoke.c"',
            '"src/sw/runtime/keyboard_input.c"',
            '"vga_text_mif"',
            '"vga_font_mif"',
        ],
    },
    "mmio-basic": _demo_software_image_selector(
        "mmio-basic", "src/sw/runtime/mmio_basic.c"
    ),
    "vga-pixel-smoke": _demo_software_image_selector(
        "vga-pixel-smoke", "src/sw/runtime/vga_pixel_smoke.c"
    ),
    "console-demo": _demo_software_image_selector(
        "console-demo", "src/sw/runtime/console_demo.c"
    ),
    "hello-name": _demo_software_image_selector(
        "hello-name", "src/sw/runtime/hello_name_minimal.c"
    ),
    "hello-name-explicit": _demo_software_image_selector(
        "hello-name-explicit", "src/sw/runtime/hello_name_explicit.c"
    ),
    "uart-application-input": _demo_software_image_selector(
        "uart-application-input",
        "src/sw/runtime/uart_application_input_smoke.c",
    ),
    "fpga-demo": _demo_software_image_selector(
        "fpga-demo", "src/sw/runtime/fpga_demo.c"
    ),
    "frog-welcome": _demo_software_image_selector(
        "frog-welcome", "src/sw/runtime/frog_welcome.c"
    ),
    "snake-game": _demo_software_image_selector(
        "snake-game", "src/sw/runtime/snake_game.c"
    ),
    "dino-game": _demo_software_image_selector(
        "dino-game", "src/sw/runtime/dino_game.c"
    ),
    "tic-tac-toe": _demo_software_image_selector(
        "tic-tac-toe", "src/sw/runtime/tic_tac_toe.c"
    ),
    "tetris-game": _demo_software_image_selector(
        "tetris-game", "src/sw/runtime/tetris_game.c"
    ),
    "snake-native": _demo_software_image_selector(
        "snake-native", "src/sw/runtime/snake_native_main.c"
    ),
    "snake-basic": _demo_software_image_selector(
        "snake-basic", "src/sw/runtime/snake_basic_main.c"
    ),
    "basic-computer": _demo_software_image_selector(
        "basic-computer", "src/sw/runtime/basic_computer_main.c"
    ),
    "basic-stress": _demo_software_image_selector(
        "basic-stress", "src/sw/runtime/basic_stress_main.c"
    ),
    "illegal-trap-runtime": _illegal_trap_software_image_selector(),
}


def _soc_software_image_sim_selector(selector: str, top: str) -> dict:
    return {
        "execution": "soc-simulation",
        "descriptor": f"src/dv/rv_cpu/smoke/{selector}.dv.json",
        "test_descriptor": f"src/dv/rv_cpu/tests/{selector}.software-test.json",
        "tb_package": "src/dv/rv_cpu/tb/soc_software_tb_pkg.sv",
        "testbench": f"src/dv/rv_cpu/tests/{top}.sv",
        "top": top,
        "descriptor_markers": [
            '"schema": "frog.dv_smoke.v0"',
            f'"selector": "{selector}"',
            '"regression_level": "level1"',
            '"soc-software-integration"',
            '"execution": "soc-simulation"',
            top,
            "SoC software TB summary:",
            "RESULT: PASS",
        ],
    }


def _demo_software_image_sim_selector(selector: str) -> dict:
    return {
        "execution": "contract-only",
        "descriptor": f"src/dv/rv_cpu/smoke/{selector}.dv.json",
        "descriptor_markers": [
            '"schema": "frog.dv_smoke.v0"',
            f'"selector": "{selector}"',
            '"regression_level": "level1"',
            '"software-image-demo-contract"',
            "all four memory MIF outputs",
            '"execution": "contract-only"',
        ],
    }


SOFTWARE_IMAGE_SIM_SELECTORS = {
    "c-smoke": _soc_software_image_sim_selector(
        "c-smoke", "tb_soc_software_c_smoke"
    ),
    "mmio-basic": {
        "execution": "soc-simulation",
        "descriptor": "src/dv/rv_cpu/smoke/mmio-basic.dv.json",
        "test_descriptor": "src/dv/rv_cpu/tests/mmio-basic.software-test.json",
        "tb_package": "src/dv/rv_cpu/tb/soc_software_tb_pkg.sv",
        "testbench": "src/dv/rv_cpu/tests/tb_soc_software_mmio_basic.sv",
        "descriptor_markers": [
            '"schema": "frog.dv_smoke.v0"',
            '"selector": "mmio-basic"',
            '"regression_level": "level1"',
            '"soc-software-integration"',
            "tb_soc_software_mmio_basic",
            '"retire-reference-model"',
        ],
    },
    "vga-pixel-smoke": _soc_software_image_sim_selector(
        "vga-pixel-smoke", "tb_soc_software_vga_pixel_smoke"
    ),
    "console-demo": _soc_software_image_sim_selector(
        "console-demo", "tb_soc_software_console_demo"
    ),
    "hello-name": _soc_software_image_sim_selector(
        "hello-name", "tb_soc_software_hello_name"
    ),
    "hello-name-explicit": {
        **_soc_software_image_sim_selector(
            "hello-name-explicit", "tb_soc_software_hello_name"
        ),
        "testbench": "src/dv/rv_cpu/tests/tb_soc_software_hello_name.sv",
    },
    "uart-application-input": _soc_software_image_sim_selector(
        "uart-application-input",
        "tb_soc_software_uart_application_input",
    ),
    "tetris-game": _soc_software_image_sim_selector(
        "tetris-game", "tb_soc_software_tetris_game"
    ),
    "illegal-trap-runtime": {
        "execution": "soc-simulation",
        "descriptor": "src/dv/rv_cpu/smoke/illegal-trap-runtime.dv.json",
        "test_descriptor": "src/dv/rv_cpu/tests/illegal-trap-runtime.software-test.json",
        "tb_package": "src/dv/rv_cpu/tb/soc_software_tb_pkg.sv",
        "testbench": "src/dv/rv_cpu/tests/tb_soc_software_illegal_trap_runtime.sv",
        "top": "tb_soc_software_illegal_trap_runtime",
        "descriptor_markers": [
            '"schema": "frog.dv_smoke.v0"',
            '"selector": "illegal-trap-runtime"',
            '"regression_level": "level1"',
            '"soc-software-integration"',
            "tb_soc_software_illegal_trap_runtime",
            '"retire-reference-model"',
        ],
    },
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


def _value_after_flag(args: List[str], *names: str) -> Optional[str]:
    for name in names:
        if name in args:
            index = args.index(name)
            if index + 1 >= len(args):
                return None
            return args[index + 1]
    return None


def _check_file_markers(relative_path: str, markers: List[str]) -> dict:
    path = REPO_ROOT / relative_path
    item = {"path": relative_path, "ok": True, "missing": []}
    if not path.exists():
        item["ok"] = False
        item["missing"] = ["file"]
        return item

    text = path.read_text(encoding="utf-8")
    item["missing"] = [marker for marker in markers if marker not in text]
    item["ok"] = not item["missing"]
    return item


def _memory_map_check_item(report: dict) -> dict:
    return {
        "path": memory_map.CONFIG_RELATIVE.as_posix(),
        "ok": report["ok"],
        "missing": [],
        "notes": [
            f"{item.get('code')}: {item.get('yaml_key')}: {item.get('message')}"
            for item in report.get("diagnostics", [])
        ],
        "diagnostics": report.get("diagnostics", []),
    }


def run_memory_map(generate: bool = False) -> dict:
    try:
        return (
            memory_map.generate_contract(REPO_ROOT)
            if generate
            else memory_map.check_contract(REPO_ROOT)
        )
    except memory_map.MemoryMapError as exc:
        return {
            "schema": memory_map.REPORT_SCHEMA,
            "ok": False,
            "action": "generate" if generate else "check",
            "diagnostics": [exc.diagnostic()],
        }


def run_config_qa() -> dict:
    checks = [
        _validate_config_file(path, markers)
        for path, markers in CONFIG_REQUIREMENTS.items()
    ]
    memory_report = run_memory_map()
    checks.append(_memory_map_check_item(memory_report))
    return {
        "ok": all(check["ok"] for check in checks),
        "checks": checks,
        "memory_map": memory_report,
    }


def _run_command(command: List[str], cwd: Path, timeout: int = 30) -> dict:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "command": command,
            "returncode": None,
            "output": exc.stdout or f"command timed out after {timeout} seconds",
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
    rtl_root = src_dir / "rtl"
    common_dir = rtl_root / "common"
    cpu_dir = rtl_root / "rv_cpu"
    vga_dir = cpu_dir / "rv_vga_subsystem"
    ps2_dir = rtl_root / "ps2_keyboard"
    uart_dir = rtl_root / "uart_ctrl"
    common_dir.mkdir(parents=True, exist_ok=True)
    cpu_dir.mkdir(parents=True, exist_ok=True)
    vga_dir.mkdir(parents=True, exist_ok=True)
    ps2_dir.mkdir(parents=True, exist_ok=True)
    uart_dir.mkdir(parents=True, exist_ok=True)
    pkg_path = cpu_dir / "rv_pkg.sv"
    macros_path = common_dir / "macros.svh"
    shutil.copy2(REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_pkg.sv", pkg_path)
    shutil.copy2(REPO_ROOT / "src" / "rtl" / "common" / "macros.svh", macros_path)
    cpu_sources = [
        "rv_regfile.sv",
        "rv_ctrl.sv",
        "rv_csr.sv",
        "rv_if.sv",
        "rv_dec.sv",
        "rv_exe.sv",
        "rv_ma.sv",
        "rv_wb.sv",
        "rv_cpu.sv",
        "rv_imem.sv",
        "rv_dmem_ram.sv",
        "rv_mmio.sv",
        "rv_ls.sv",
        "rv_memory_subsystem.sv",
        "rv_uart_host_ctrl.sv",
    ]
    for source in cpu_sources:
        shutil.copy2(REPO_ROOT / "src" / "rtl" / "rv_cpu" / source, cpu_dir / source)
    vga_sources = [
        "rv_vga_text_ram.sv",
        "rv_vga_text_mem_wrap.sv",
        "rv_vga_font_ram.sv",
        "rv_vga_font_mem_wrap.sv",
        "rv_vga_sync_gen.sv",
        "rv_graphics_engine.sv",
        "rv_vga_subsystem.sv",
    ]
    for source in vga_sources:
        shutil.copy2(
            REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_vga_subsystem" / source,
            vga_dir / source,
        )
    ps2_sources = ["ps2_keyboard_rx.sv", "ps2_keyboard.sv"]
    for source in ps2_sources:
        shutil.copy2(
            REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / source,
            ps2_dir / source,
        )
    uart_sources = [
        "uart_ctrl_rx.sv",
        "uart_ctrl_tx.sv",
        "uart_application_input.sv",
        "uart_ctrl_packet_rx.sv",
        "uart_ctrl_packet_tx.sv",
        "uart_ctrl.sv",
        "uart_ctrl_cr_mmio.sv",
        "uart_ctrl_standalone.sv",
    ]
    uart_pkg_path = uart_dir / "uart_ctrl_pkg.sv"
    shutil.copy2(REPO_ROOT / "src" / "rtl" / "uart_ctrl" / "uart_ctrl_pkg.sv",
                 uart_pkg_path)
    for source in uart_sources:
        shutil.copy2(REPO_ROOT / "src" / "rtl" / "uart_ctrl" / source,
                     uart_dir / source)
    smoke_path = build_dir / "rtl_compile_smoke.sv"
    smoke_path.write_text(
        """module rtl_compile_smoke
(
    input logic clk,
    input logic rst
);
    logic debug_halt_req;
    logic clk_25MHz;
    logic debug_pc_rst;
    logic debug_halt_ack;
    logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [rv_pkg::RV_XLEN-1:0] dmem_rd_data_Q104H;
    logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H;
    logic imem_rd_en_Q100H;
    rv_pkg::t_core2mem_req core2dmem_req_Q103H;
    logic core2dmem_req_valid_Q103H;
    logic core2dmem_ready_Q103H;
    rv_pkg::t_host_mem_req host_mem_req;
    rv_pkg::t_host_mem_resp host_mem_resp;
    rv_pkg::t_fpga_inputs fpga_inputs;
    rv_pkg::t_fpga_outputs fpga_outputs;
    rv_pkg::t_mmio_regs mmio_regs;
    rv_pkg::t_vga_outputs vga_outputs;
    rv_pkg::t_vga_status vga_status;
    rv_pkg::t_retire retire_Q104H;
    logic retire_valid_Q104H;

    assign debug_halt_req = 1'b0;
    assign clk_25MHz = clk;
    assign debug_pc_rst = 1'b0;
    assign host_mem_req = '0;
    assign fpga_inputs = '0;

    rv_cpu u_rv_cpu (
        .clk                          (clk),
        .rst                          (rst),
        .debug_halt_req               (debug_halt_req),
        .debug_pc_rst                 (debug_pc_rst),
        .debug_halt_ack               (debug_halt_ack),
        .imem_instruction_Q101H       (imem_instruction_Q101H),
        .dmem_rd_data_Q104H           (dmem_rd_data_Q104H),
        .imem_word_addr_Q100H         (imem_word_addr_Q100H),
        .imem_rd_en_Q100H             (imem_rd_en_Q100H),
        .core2dmem_req_Q103H          (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H    (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H        (core2dmem_ready_Q103H),
        .retire_Q104H                 (retire_Q104H),
        .retire_valid_Q104H           (retire_valid_Q104H)
    );

    rv_memory_subsystem u_rv_memory_subsystem (
        .clk                          (clk),
        .clk_25MHz                    (clk_25MHz),
        .rst                          (rst),
        .imem_word_addr_Q100H         (imem_word_addr_Q100H),
        .imem_rd_en_Q100H             (imem_rd_en_Q100H),
        .core2dmem_req_Q103H          (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H    (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H        (core2dmem_ready_Q103H),
        .host_mem_req                (host_mem_req),
        .fpga_inputs                  (fpga_inputs),
        .imem_instruction_Q101H       (imem_instruction_Q101H),
        .dmem_rd_data_Q104H           (dmem_rd_data_Q104H),
        .host_mem_resp               (host_mem_resp),
        .fpga_outputs                 (fpga_outputs),
        .mmio_regs                    (mmio_regs),
        .vga_outputs                  (vga_outputs),
        .vga_status                   (vga_status)
    );

endmodule
""",
        encoding="utf-8",
    )

    work_lib = build_dir / "work"
    cpu_sources_without_bridge = [
        source for source in cpu_sources if source != "rv_uart_host_ctrl.sv"
    ]
    vlog_sources = (
        [str(pkg_path), str(uart_pkg_path)]
        + [str(cpu_dir / source) for source in cpu_sources_without_bridge]
        + [str(vga_dir / source) for source in vga_sources]
        + [str(ps2_dir / source) for source in ps2_sources]
        + [str(uart_dir / source) for source in uart_sources]
        + [str(cpu_dir / "rv_uart_host_ctrl.sv"), str(smoke_path)]
    )
    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{src_dir}",
            f"+incdir+{rtl_root}",
            *vlog_sources,
        ],
    ]
    results = [_run_command(command, REPO_ROOT, timeout=60) for command in commands]
    ok = all(result["ok"] for result in results)
    combined_output = "\n".join((result.get("output") or "") for result in results)
    error_lines = [] if ok else _extract_sim_errors(combined_output)
    log_meta = _write_builder_log(
        "rtl_compile",
        _command_transcript("rtl_compile", str(build_dir), results),
    )
    return {
        "status": "run",
        "workdir": str(build_dir),
        "commands": results,
        "ok": ok,
        "error_lines": error_lines,
        **log_meta,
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

    checks.extend(_memory_geometry_checks())
    memory_report = run_memory_map()
    checks.append(_memory_map_check_item(memory_report))
    structure_check = rtl_structure_check.run_check(REPO_ROOT)
    checks.append({
        "path": "tools/ci_check/rtl_structure_check.py",
        "ok": structure_check["ok"],
        "missing": [],
        "notes": [
            f"{item['rule']}: {item['path']}:{item['line']}: {item['message']}"
            for item in structure_check["diagnostics"][:20]
        ],
        "diagnostic_count": structure_check["summary"]["diagnostics"],
    })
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

    if not dry_run and (run_simulator or not static_ok):
        # Keep a durable transcript for simulator runs and static failures.
        if "log_path" not in simulator_compile:
            failed = [check for check in checks if not check["ok"]]
            body_lines = [
                "FROG builder rtl_compile log",
                f"static_ok: {static_ok}",
                f"simulator_status: {simulator_compile.get('status')}",
                f"simulator_reason: {simulator_compile.get('reason', '')}",
                "",
                f"checks: {sum(1 for check in checks if check['ok'])}/{len(checks)} passed",
            ]
            if failed:
                body_lines.append("static failures:")
                for check in failed:
                    body_lines.append(f"  - {check['path']}")
                    if check.get("missing"):
                        body_lines.append(
                            "    missing markers: " + ", ".join(check["missing"])
                        )
                    for note in check.get("notes") or []:
                        body_lines.append("    note: " + note)
            simulator_compile.update(
                _write_builder_log("rtl_compile", "\n".join(body_lines) + "\n")
            )

    return {
        "target": "rtl_compile",
        "mode": "bootstrap",
        "ok": static_ok and simulator_compile["ok"],
        "checks": checks,
        "structure_check": structure_check,
        "memory_map": memory_report,
        "simulator_compile": simulator_compile,
    }


def run_software_image(
    selector: str,
    dry_run: bool = False,
    toolchain_backend: str = "native",
    compile_defines: Optional[List[str]] = None,
) -> dict:
    selected = SOFTWARE_IMAGE_SELECTORS.get(selector)
    if selected is None:
        return {
            "target": "software_image",
            "selector": selector,
            "ok": False,
            "error": f"unsupported software image selector '{selector}'",
            "supported_selectors": sorted(SOFTWARE_IMAGE_SELECTORS),
        }

    manifest = json.loads((REPO_ROOT / selected["manifest"]).read_text(encoding="utf-8"))
    memory_report = run_memory_map()
    selector_diagnostics = []
    try:
        model = memory_map.load_repo_model(REPO_ROOT)
        memory_map.validate_selector_manifest(
            manifest, model, source=selected["manifest"]
        )
    except memory_map.MemoryMapError as exc:
        selector_diagnostics.append(exc.diagnostic())
    manifest_inputs = [
        *manifest["sources"],
        manifest["linker_script"],
        manifest["memory_map"],
    ]
    required_files = list(dict.fromkeys([
        *selected["required_files"],
        *manifest_inputs,
    ]))
    checks = [_check_file_markers(path, []) for path in required_files]
    checks.append(_check_file_markers(selected["manifest"], selected["manifest_markers"]))
    checks.append(_memory_map_check_item(memory_report))
    checks.append({
        "path": selected["manifest"],
        "ok": not selector_diagnostics,
        "missing": [],
        "notes": [
            f"{item.get('code')}: {item.get('yaml_key')}: {item.get('message')}"
            for item in selector_diagnostics
        ],
        "diagnostics": selector_diagnostics,
    })
    ok = all(check["ok"] for check in checks)

    configured_output = Path(manifest["output_root"])
    output_dir = (REPO_ROOT / configured_output).resolve()
    generated_root = (REPO_ROOT / "workdir" / "build" / "software_images").resolve()
    if configured_output.is_absolute() or generated_root not in output_dir.parents:
        return {
            "target": "software_image", "selector": selector, "ok": False,
            "error": "software image output_root must select a child of workdir/build/software_images",
            "supported_selectors": sorted(SOFTWARE_IMAGE_SELECTORS),
        }
    artifacts = {
        name: _repo_relative(output_dir / f"{selector}.{suffix}")
        for name, suffix in manifest["artifact_suffixes"].items()
    }
    build_report = {
        "ok": ok,
        "compiler": "not-run",
        "toolchain_backend": toolchain_backend,
        "reason": (
            "dry-run validated selector, inputs, and artifact plan"
            if ok else "required software-image input validation failed"
        ),
        "commands": [],
        "written": [],
    }
    if not dry_run:
        build_report = software_image.build(
            REPO_ROOT,
            REPO_ROOT / selected["manifest"],
            output_dir,
            toolchain_backend=toolchain_backend,
            compile_defines=tuple(compile_defines or ()),
        )
        if not ok:
            software_image.clear_declared_outputs(output_dir, selector)
            build_report["ok"] = False
            if build_report["reason"] == "software image built":
                failed_paths = [check["path"] for check in checks if not check["ok"]]
                build_report["reason"] = (
                    "required software-image input validation failed: "
                    + ", ".join(failed_paths)
                )

    return {
        "target": "software_image",
        "selector": selector,
        "mode": "build",
        "dry_run": dry_run,
        "ok": ok and build_report["ok"],
        "checks": checks,
        "memory_map": memory_report,
        "artifacts": artifacts,
        "written": build_report["written"],
        "commands": build_report["commands"],
        "compiler": build_report["compiler"],
        "toolchain_backend": build_report.get(
            "toolchain_backend", toolchain_backend
        ),
        "reason": build_report["reason"],
    }


def run_quartus_synth(
    selector: str,
    dry_run: bool = False,
    software_toolchain: str = "native",
) -> dict:
    return quartus_flow.run(
        REPO_ROOT, selector, "quartus_synth", run_software_image,
        dry_run=dry_run,
        software_toolchain=software_toolchain,
    )


def run_quartus_full_compile(
    selector: str,
    dry_run: bool = False,
    software_toolchain: str = "native",
) -> dict:
    return quartus_flow.run(
        REPO_ROOT, selector, "quartus_full_compile", run_software_image,
        dry_run=dry_run,
        software_toolchain=software_toolchain,
    )


def run_mif_reload(
    selector: str,
    dry_run: bool = False,
    software_toolchain: str = "native",
    base_selector: Optional[str] = None,
) -> dict:
    base_selector = base_selector or selector
    if base_selector not in SOFTWARE_IMAGE_SELECTORS:
        supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
        return {
            "schema": quartus_flow.FLOW_SCHEMA,
            "target": quartus_flow.RELOAD_FLOW,
            "selector": selector,
            "base_selector": base_selector,
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": f"unsupported FPGA base selector '{base_selector}'; supported: {supported}",
            "written": [],
        }
    return quartus_flow.run_mif_reload(
        REPO_ROOT, selector, run_software_image,
        dry_run=dry_run,
        software_toolchain=software_toolchain,
        base_selector=base_selector,
    )


def _software_image_action_parser(action: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=f"frog-build {action}",
        description=(
            "Build the selected RISC-V software image and its MIF artifacts. "
            "This does not run Quartus, create a SOF, or touch an FPGA board."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "-selector", "--selector", default="c-smoke",
        help=(
            "Registered software-image name to build (default: c-smoke); "
            "for example fpga-demo."
        ),
    )
    parser.add_argument(
        "-software_toolchain", "--software-toolchain",
        choices=software_image.TOOLCHAIN_BACKENDS,
        default="native",
        help="Run GCC/binutils natively or through the default WSL distribution.",
    )
    parser.add_argument(
        "-dry_run", "--dry-run", action="store_true", dest="dry_run",
        help="Validate inputs and show planned artifacts without compiling or writing output.",
    )
    parser.add_argument(
        "-json", "--json", action="store_true", dest="as_json",
        help="Emit the software-image report as JSON.",
    )
    return parser


def _quartus_action_parser(action: str) -> argparse.ArgumentParser:
    normalized_action = action.lstrip("-").replace("-", "_")
    parser = argparse.ArgumentParser(
        prog=f"frog-build {action}",
        description=DIRECT_FPGA_ACTION_DESCRIPTIONS.get(
            normalized_action,
            "Run or validate one builder-owned DE10-Lite Quartus flow.",
        ),
        allow_abbrev=False,
    )
    if normalized_action == "mif_reload":
        parser.add_argument(
            "-base_selector", "--base-selector",
            help=(
                "Use this registered selector's authenticated full compile as "
                "the fitted-design base (default: target selector)."
            ),
        )
    parser.add_argument(
        "-selector", "--selector", default=quartus_flow.DEFAULT_SELECTOR,
        help=f"Registered software-image selector (default: {quartus_flow.DEFAULT_SELECTOR}).",
    )
    parser.add_argument(
        "-software_toolchain", "--software-toolchain",
        choices=software_image.TOOLCHAIN_BACKENDS,
        default="native",
        help="Build the selected software image natively or in WSL.",
    )
    parser.add_argument(
        "-dry_run", "--dry-run", action="store_true", dest="dry_run",
        help="Validate the flow contract without tools or generated output.",
    )
    parser.add_argument(
        "-json", "--json", action="store_true", dest="as_json",
        help="Emit the normalized flow report as JSON.",
    )
    return parser


def _safe_program_action_parser(action: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=f"frog-build {action}",
        description=(
            "Program an existing builder-authenticated DE10-Lite SOF over "
            "USB-Blaster JTAG. This does not compile RTL, rebuild software, "
            "or create a new SOF."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "-base_selector", "--base-selector",
        help=(
            "For a reload artifact, authenticate against this registered fitted "
            "base selector (default: target selector)."
        ),
    )
    parser.add_argument(
        "-selector", "--selector", default=quartus_flow.DEFAULT_SELECTOR,
        help=f"Registered software-image selector (default: {quartus_flow.DEFAULT_SELECTOR}).",
    )
    parser.add_argument(
        "-artifact_flow", "--artifact-flow", choices=fpga_program.ARTIFACT_FLOWS,
        default="auto",
        help=(
            "Choose auto, full, or reload artifact evidence (default: auto). "
            "auto prefers a declared reload result; invalid evidence never "
            "silently falls back."
        ),
    )
    parser.add_argument(
        "-quartus_pgm", "--quartus-pgm",
        help=(
            "Optional absolute, PATH-resolved, or repository-relative "
            "quartus_pgm executable path."
        ),
    )
    parser.add_argument(
        "-cable", "--cable",
        help=(
            "Exact USB-Blaster name or numeric discovery index; needed only "
            "when more than one cable is found."
        ),
    )
    parser.add_argument(
        "-dry_run", "--dry-run", action="store_true", dest="dry_run",
        help="Validate paths and command shapes without inspecting hardware or programming.",
    )
    parser.add_argument(
        "-json", "--json", action="store_true", dest="as_json",
        help="Emit the normalized programming report as JSON.",
    )
    return parser


def _sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verified_prebuilt_software_image(
    selector: str,
    required_compile_defines: Optional[List[str]] = None,
) -> dict:
    """Validate a generated image without silently accepting stale binaries."""
    planned = dict(run_software_image(selector, dry_run=True))
    if not planned["ok"]:
        planned["reason"] = "prebuilt input contract validation failed"
        return planned

    manifest_path = REPO_ROOT / planned["artifacts"]["image_manifest"]
    errors: List[str] = []
    try:
        generated = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        planned.update(
            ok=False,
            compiler="prebuilt",
            reason=f"generated image manifest is unavailable or invalid: {exc}",
        )
        return planned

    if generated.get("schema") != "frog.generated_software_image.v1":
        errors.append("generated manifest schema is not frog.generated_software_image.v1")
    if generated.get("status") != "success":
        errors.append("generated manifest status is not success")
    if generated.get("selector") != selector:
        errors.append("generated manifest selector does not match the request")

    selector_manifest_path = (
        REPO_ROOT / SOFTWARE_IMAGE_SELECTORS[selector]["manifest"]
    )
    source_manifest = json.loads(
        selector_manifest_path.read_text(encoding="utf-8")
    )
    generated_sources = {
        record.get("path") for record in generated.get("sources", [])
    }
    if generated_sources != set(source_manifest["sources"]):
        errors.append("generated source set does not match the selector manifest")
    expected_dependencies = set(software_image.provenance_dependency_paths(
        REPO_ROOT, selector_manifest_path, source_manifest
    ))
    generated_dependencies = {
        record.get("path") for record in generated.get("dependencies", [])
    }
    if generated_dependencies != expected_dependencies:
        errors.append(
            "generated dependency set does not match current selector, "
            "headers, linker script, and memory map"
        )
    if generated.get("linker_script") != source_manifest["linker_script"]:
        errors.append("generated linker script does not match the selector manifest")
    if generated.get("memory_map") != source_manifest["memory_map"]:
        errors.append("generated memory map does not match the selector manifest")
    for key, value in source_manifest.get("expected_signature", {}).items():
        if generated.get("expected_signature", {}).get(key) != value:
            errors.append(
                "generated expected signature does not match the selector manifest"
            )
            break
    for generated_key, source_key in (
        ("isa", "architecture"),
        ("abi", "abi"),
        ("entry", "entry"),
    ):
        if generated.get(generated_key) != source_manifest.get(source_key):
            errors.append(
                f"generated {generated_key} does not match the selector manifest"
            )
    try:
        current_memory_map = memory_map.load_repo_model(REPO_ROOT)
    except memory_map.MemoryMapError as exc:
        errors.append(f"current memory map is invalid: {exc.message}")
    else:
        if generated.get("memory_map_schema") != memory_map.MODEL_SCHEMA:
            errors.append("generated memory-map schema is stale")
        if generated.get("memory_map_sha256") != current_memory_map.canonical_sha256:
            errors.append("generated memory-map hash does not match current YAML")

    compile_flags = generated.get("toolchain", {}).get("compile_flags", [])
    for define in required_compile_defines or ():
        if f"-D{define}" not in compile_flags:
            errors.append(
                "generated compile flags are missing required define: " + define
            )

    def validate_record(record: dict, kind: str) -> None:
        path_text = record.get("path")
        if not path_text:
            errors.append(f"{kind} record has no path")
            return
        path = (REPO_ROOT / path_text).resolve()
        try:
            path.relative_to(REPO_ROOT.resolve())
        except ValueError:
            errors.append(f"{kind} escapes the repository: {path_text}")
            return
        if not path.is_file():
            errors.append(f"{kind} is missing: {path_text}")
            return
        expected_hash = record.get("sha256")
        if not expected_hash or _sha256_path(path) != expected_hash:
            errors.append(f"{kind} hash mismatch: {path_text}")

    for source in generated.get("sources", []):
        validate_record(source, "source")
    for dependency in generated.get("dependencies", []):
        validate_record(dependency, "dependency")
    for name, artifact in generated.get("artifacts", {}).items():
        validate_record(artifact, f"artifact {name}")

    required_artifacts = {
        "imem_bin", "dmem_bin", "vga_text_bin", "vga_font_bin",
        "image_manifest",
    }
    missing = sorted(required_artifacts - set(planned["artifacts"]))
    if missing:
        errors.append("planned artifacts missing: " + ", ".join(missing))
    missing = sorted(
        (required_artifacts - {"image_manifest"})
        - set(generated.get("artifacts", {}))
    )
    if missing:
        errors.append("generated artifacts missing: " + ", ".join(missing))
    for name in sorted(required_artifacts - {"image_manifest"}):
        generated_record = generated.get("artifacts", {}).get(name, {})
        generated_path = generated_record.get("path")
        planned_path = planned["artifacts"].get(name)
        if generated_path and planned_path and generated_path != planned_path:
            errors.append(
                f"artifact {name} path does not match planned output: "
                f"{generated_path} != {planned_path}"
            )

    planned.update(
        mode="prebuilt",
        dry_run=False,
        ok=not errors,
        compiler="prebuilt",
        reason=(
            "prebuilt image manifest, source/dependency/artifact hashes verified"
            if not errors else "; ".join(errors)
        ),
        written=[],
        commands=[],
    )
    return planned


def run_safe_program(
    selector: str,
    dry_run: bool = False,
    artifact_flow: str = "auto",
    quartus_pgm_path: Optional[str] = None,
    cable: Optional[str] = None,
    base_selector: Optional[str] = None,
) -> dict:
    if selector not in SOFTWARE_IMAGE_SELECTORS:
        supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
        return {
            "schema": fpga_program.PROGRAM_SCHEMA,
            "target": quartus_flow.PROGRAM_FLOW,
            "selector": selector,
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": (
                f"unsupported FPGA image selector '{selector}'; supported: "
                + supported
            ),
            "remediation": "Choose a registered software-image selector.",
            "written": [],
        }
    base_selector = base_selector or selector
    if base_selector not in SOFTWARE_IMAGE_SELECTORS:
        supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
        return {
            "schema": fpga_program.PROGRAM_SCHEMA,
            "target": quartus_flow.PROGRAM_FLOW,
            "selector": selector,
            "base_selector": base_selector,
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": f"unsupported FPGA base selector '{base_selector}'; supported: {supported}",
            "remediation": "Choose a registered software-image selector.",
            "written": [],
        }
    return fpga_program.run(
        REPO_ROOT,
        selector,
        _verified_prebuilt_software_image,
        dry_run=dry_run,
        artifact_flow=artifact_flow,
        quartus_pgm=quartus_pgm_path,
        cable=cable,
        base_selector=base_selector,
    )


def _binary_readmemh(data: bytes, word_bytes: int) -> str:
    """Encode little-endian target bytes for SystemVerilog $readmemh."""
    if word_bytes <= 0:
        raise ValueError("word_bytes must be positive")
    width = word_bytes * 2
    lines = []
    for offset in range(0, len(data), word_bytes):
        chunk = data[offset:offset + word_bytes].ljust(word_bytes, b"\0")
        lines.append(f"{int.from_bytes(chunk, byteorder='little'):0{width}x}")
    return "\n".join(lines) + ("\n" if lines else "")


def _image_sentinel(data: bytes) -> tuple[int, int]:
    for index, value in enumerate(data):
        if value != 0xA5:
            return index, value
    return (0, data[0]) if data else (0, 0)


def _image_unit_metadata(data: bytes, unit_bytes: int) -> tuple[int, int, int]:
    if not data or unit_bytes <= 0:
        raise ValueError("software image region must contain at least one unit")
    unit_count = (len(data) + unit_bytes - 1) // unit_bytes
    first = int.from_bytes(data[:unit_bytes].ljust(unit_bytes, b"\0"), "little")
    last_start = (unit_count - 1) * unit_bytes
    last = int.from_bytes(
        data[last_start:last_start + unit_bytes].ljust(unit_bytes, b"\0"),
        "little",
    )
    return unit_count, first, last


def _soc_oracle_contract(selector: str, selected: dict) -> tuple[dict, dict]:
    relative_path = selected["test_descriptor"]
    item = {"path": relative_path, "ok": True, "missing": [], "notes": []}
    contract: dict = {}
    try:
        contract = json.loads((REPO_ROOT / relative_path).read_text(encoding="utf-8"))
        manifest = json.loads((
            REPO_ROOT / SOFTWARE_IMAGE_SELECTORS[selector]["manifest"]
        ).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        item.update(ok=False, notes=[f"unable to load oracle contract: {exc}"])
        return item, contract
    if selected.get("contract_schema") == rv32i_conformance.TEST_SCHEMA:
        signature = contract.get("expected_signature")
        contract = {
            **contract,
            "selector": selector,
            "execution": "soc-simulation",
            "testbench": selected["testbench"],
            "top": selected["top"],
            "retire_model": "independent-rv32i-commit",
            "pass_signature": {
                "symbol": "frog_test_signature",
                "region": "dmem",
                "offset": "0x0",
                "value": signature,
            },
            "completion": {"region": "dmem", "offset": "0x0", "value": signature},
            "oracles": [contract.get("oracle")],
        }


    required = {
        "execution", "testbench", "top", "timeout_cycles", "retire_model",
        "pass_signature", "completion", "oracles",
    }
    item["missing"] = sorted(required - set(contract))
    errors = []
    if contract.get("selector") != selector:
        errors.append("selector does not match requested software image")
    if contract.get("execution") != "soc-simulation":
        errors.append("execution must be soc-simulation")
    if contract.get("testbench") != selected["testbench"]:
        errors.append("testbench does not match builder selector")
    if contract.get("top") != selected.get("top", "tb_soc_software_mmio_basic"):
        errors.append("top does not match builder selector")
    if not isinstance(contract.get("timeout_cycles"), int) or \
            contract.get("timeout_cycles", 0) <= 0:
        errors.append("timeout_cycles must be a positive integer")
    if not isinstance(contract.get("oracles"), list) or not contract.get("oracles"):
        errors.append("oracles must be a non-empty list")
    compile_defines = contract.get("compile_defines", [])
    if not isinstance(compile_defines, list) or any(
        not isinstance(item, str) or
        re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?", item) is None
        for item in compile_defines
    ):
        errors.append("compile_defines must contain only NAME or NAME=VALUE")
    completion = contract.get("completion") or {}
    signature = contract.get("pass_signature") or {}
    expected_signature = manifest.get("expected_signature") or {}
    if completion.get("region") != "dmem" or completion.get("offset") != "0x0":
        errors.append("completion must use canonical dmem offset 0x0")
    if completion.get("value") != signature.get("value"):
        errors.append("completion value does not match pass signature")
    for key in ("symbol", "value"):
        if signature.get(key) != expected_signature.get(key):
            errors.append(
                f"pass signature {key} does not match software manifest"
            )
    for key in ("region", "offset"):
        if key in expected_signature and \
                completion.get(key) != expected_signature.get(key):
            errors.append(
                f"completion {key} does not match software manifest"
            )
    item["notes"] = errors
    item["ok"] = not item["missing"] and not errors
    return item, contract


def run_software_image_sim(
    selector: str,
    dry_run: bool = False,
    prebuilt: bool = False,
    toolchain_backend: str = "native",
) -> dict:
    selected = SOFTWARE_IMAGE_SIM_SELECTORS.get(selector)
    if selected is None:
        return {
            "target": "software_image_sim",
            "selector": selector,
            "ok": False,
            "error": f"unsupported software image simulation selector '{selector}'",
            "supported_selectors": sorted(SOFTWARE_IMAGE_SIM_SELECTORS),
        }

    execution = selected.get("execution", "contract-only")
    image_report = run_software_image(
        selector, dry_run=True, toolchain_backend=toolchain_backend
    )
    oracle_contract: dict = {}
    checks = [
        _check_file_markers(selected["descriptor"], selected["descriptor_markers"]),
    ]
    for key, markers in (
        ("test_descriptor", (
            [
                f'"schema": "{rv32i_conformance.TEST_SCHEMA}"',
                '"expected_signature"',
                '"expected_traps"',
                '"oracle"',
            ] if selected.get("contract_schema") == rv32i_conformance.TEST_SCHEMA
            else [
                '"schema": "frog.dv_software_test.v1"',
                '"execution": "soc-simulation"',
                '"timeout_cycles"',
                '"oracles"',
            ] if execution == "soc-simulation" else [
                '"schema": "frog.dv_software_test.v1"'
            ]
        )),
        ("tb_package", ["package soc_software_tb_pkg", "soc_software_scoreboard"]),
        ("testbench", [
            selected.get("top", "tb_soc_software_mmio_basic"),
            selected.get("summary_marker", "SoC software TB summary:"),
        ]),
    ):
        if key in selected:
            checks.append(_check_file_markers(selected[key], markers))
    if execution == "soc-simulation":
        checks.append(_check_file_markers(
            "src/dv/rv_cpu/tb/soc_software_harness.sv",
            [
                "module soc_software_harness",
                "prepare_image",
                "drive_console_sequence",
                "drive_uart_application_input_byte",
                "expect_vga_pixels",
                "expect_vga_sync_and_blanking",
            ],
        ))
        oracle_check, oracle_contract = _soc_oracle_contract(selector, selected)
        checks.append(oracle_check)
    ok = image_report["ok"] and all(check["ok"] for check in checks)
    report = {
        "target": "software_image_sim",
        "selector": selector,
        "mode": execution,
        "dry_run": dry_run,
        "ok": ok,
        "software_image": image_report,
        "oracle_contract": oracle_contract,
        "checks": checks,
        "written": [],
        "commands": [],
        "simulator": "not-run",
        "result": "planned" if dry_run and ok else ("PASS" if ok else "FAIL"),
        "reason": (
            "dry-run validated the software-image simulation plan"
            if dry_run and ok else
            "software-image simulation source-contract validation failed"
            if not ok else
            "software-image simulation source contract validated"
        ),
    }
    if dry_run or not ok:
        return report
    if execution == "contract-only":
        report["result"] = "contract-pass"
        report["reason"] = (
            "selector is contract-only; descriptor and software-image inputs validated"
        )
        return report

    simulation_defines = oracle_contract.get("compile_defines", [])
    image_report = (
        _verified_prebuilt_software_image(selector, simulation_defines)
        if prebuilt
        else run_software_image(
            selector, dry_run=False, toolchain_backend=toolchain_backend,
            compile_defines=simulation_defines,
        )
    )
    split_host_fallback = False
    if (
        not prebuilt
        and not image_report["ok"]
        and image_report.get("compiler") == "not-found"
    ):
        verified = _verified_prebuilt_software_image(
            selector, simulation_defines
        )
        if verified["ok"]:
            image_report = verified
            split_host_fallback = True
    report["software_image"] = image_report
    report["split_host_fallback"] = split_host_fallback
    if not image_report["ok"]:
        report.update(ok=False, result="FAIL", reason=image_report["reason"])
        return report
    image_verification = (
        image_report
        if image_report.get("compiler") == "prebuilt"
        else _verified_prebuilt_software_image(
            selector, simulation_defines
        )
    )
    report["image_verification"] = {
        "ok": image_verification["ok"],
        "reason": image_verification["reason"],
    }
    if not image_verification["ok"]:
        report.update(
            ok=False,
            result="FAIL",
            reason=(
                "generated software image verification failed: "
                + image_verification["reason"]
            ),
        )
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report.update(
            ok=False,
            result="FAIL",
            reason=(
                "ModelSim tools vlib/vlog/vsim are required for "
                "SoC software simulation"
            ),
        )
        return report

    image_manifest_path = (
        REPO_ROOT / image_report["artifacts"]["image_manifest"]
    )
    if not image_manifest_path.exists():
        report.update(ok=False, result="FAIL", reason=(
            "generated software image manifest is missing after successful build"
        ))
        return report
    image_sha256 = _sha256_path(image_manifest_path)
    report["image_sha256"] = image_sha256

    run_root = REPO_ROOT / "workdir" / "soc-software" / selector
    run_root.mkdir(parents=True, exist_ok=True)
    work_lib = run_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    binary_data: dict[str, bytes] = {}
    for region in ("imem", "dmem", "vga_text", "vga_font"):
        binary_path = REPO_ROOT / image_report["artifacts"][f"{region}_bin"]
        binary_data[region] = binary_path.read_bytes()
        word_bytes = 4 if region in ("imem", "dmem") else 1
        output_path = run_root / f"{region}.hex"
        output_path.write_text(
            _binary_readmemh(binary_data[region], word_bytes), encoding="ascii"
        )
        report["written"].append(_repo_relative(output_path))

    imem_units, imem_word, imem_last_word = _image_unit_metadata(
        binary_data["imem"], 4
    )
    dmem_units, dmem_word, dmem_last_word = _image_unit_metadata(
        binary_data["dmem"], 4
    )
    text_units, _, text_last_value = _image_unit_metadata(binary_data["vga_text"], 1)
    font_units, _, font_last_value = _image_unit_metadata(binary_data["vga_font"], 1)

    try:
        geometry = _evaluate_sv_int_parameters((
            REPO_ROOT / "src" / "rtl" / "rv_cpu" / "rv_pkg.sv"
        ).read_text(encoding="utf-8"))
        imem_capacity_bytes = geometry["FROG_IMEM_SIZE_BYTES"]
    except (OSError, KeyError, ValueError) as exc:
        report.update(
            ok=False,
            result="FAIL",
            reason=f"could not derive SoC IMEM capacity: {exc}",
        )
        return report
    if len(binary_data["imem"]) > imem_capacity_bytes:
        report.update(
            ok=False,
            result="FAIL",
            reason="software image exceeds the configured SoC IMEM capacity",
        )
        return report

    text_address, text_value = _image_sentinel(binary_data["vga_text"])
    font_address, font_value = _image_sentinel(binary_data["vga_font"])

    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    vga_root = rtl_cpu / "rv_vga_subsystem"
    cpu_sources = [
        "rv_pkg.sv", "rv_regfile.sv", "rv_ctrl.sv", "rv_if.sv", "rv_dec.sv",
        "rv_exe.sv", "rv_csr.sv", "rv_ma.sv", "rv_wb.sv", "rv_cpu.sv", "rv_imem.sv",
        "rv_dmem_ram.sv", "rv_mmio.sv", "rv_ls.sv", "rv_memory_subsystem.sv",
        "rv_uart_host_ctrl.sv",
    ]
    vga_sources = [
        "rv_vga_text_ram.sv", "rv_vga_text_mem_wrap.sv", "rv_vga_font_ram.sv",
        "rv_vga_font_mem_wrap.sv", "rv_vga_sync_gen.sv",
        "rv_graphics_engine.sv", "rv_vga_subsystem.sv",
    ]
    uart_root = REPO_ROOT / "src" / "rtl" / "uart_ctrl"
    sources = (
        [str(rtl_cpu / "rv_pkg.sv"), str(uart_root / "uart_ctrl_pkg.sv")]
        + [str(rtl_cpu / name) for name in cpu_sources if name != "rv_pkg.sv"]
        + [
            str(REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / name)
            for name in ("ps2_keyboard_rx.sv", "ps2_keyboard.sv")
        ]
        + [str(vga_root / name) for name in vga_sources]
        + [str(uart_root / name) for name in (
            "uart_ctrl_rx.sv", "uart_ctrl_tx.sv", "uart_application_input.sv",
            "uart_ctrl_packet_rx.sv", "uart_ctrl_packet_tx.sv", "uart_ctrl.sv",
        )]
        + [
            str(REPO_ROOT / "src" / "dv" / "rv_cpu" / "tb" / "rv_cpu_tb_if.sv"),
            str(REPO_ROOT / "src" / "dv" / "rv_cpu" / "tb" / "rv_cpu_tb_pkg.sv"),
            str(REPO_ROOT / selected["tb_package"]),
            str(REPO_ROOT / "src" / "dv" / "rv_cpu" / "tb" / "soc_software_harness.sv"),
            str(REPO_ROOT / selected["testbench"]),
        ]
    )
    commands = [
        [vlib, str(work_lib)],
        [
            vlog, "-sv", "-work", str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            *sources,
        ],
        [
            vsim, "-c", "-quiet", "-lib", "work",
            selected.get("top", "tb_soc_software_mmio_basic"),
            f"+IMAGE_SHA256={image_sha256}",
            f"+SELECTOR={selector}",
            f"+EXPECTED_SIGNATURE={int(str(oracle_contract['pass_signature']['value']), 0):08x}",
            f"+EXPECTED_TRAPS={oracle_contract.get('expected_traps', 0)}",
            f"+TIMEOUT_CYCLES={oracle_contract.get('timeout_cycles', 12000)}",
            f"+IMEM_LOADED_WORDS={imem_units}",
            f"+TEXT_SENTINEL_ADDRESS={text_address}",
            f"+TEXT_SENTINEL_VALUE={text_value:02x}",
            f"+TEXT_LOADED_BYTES={text_units}",
            f"+TEXT_LAST_VALUE={text_last_value:02x}",
            f"+FONT_SENTINEL_ADDRESS={font_address}",
            f"+FONT_SENTINEL_VALUE={font_value:02x}",
            f"+FONT_LOADED_BYTES={font_units}",
            f"+FONT_LAST_VALUE={font_last_value:02x}",
            f"+IMEM_INITIAL_WORD={imem_word:08x}",
            f"+IMEM_LAST_WORD={imem_last_word:08x}",
            f"+DMEM_LOADED_WORDS={dmem_units}",
            f"+DMEM_INITIAL_WORD={dmem_word:08x}",
            f"+DMEM_LAST_WORD={dmem_last_word:08x}",
            "-do", "run -all; quit -f",
        ],
    ]
    sim_output = ""
    for index, command in enumerate(commands):
        command_report = _run_command(
            command, run_root, timeout=120 if index == 2 else 30
        )
        report["commands"].append(command_report)
        if index == 2:
            sim_output = command_report["output"]
        if not command_report["ok"]:
            report.update(
                ok=False,
                result="FAIL",
                reason="SoC software ModelSim command failed",
            )
            break
    else:
        summary_marker = selected.get("summary_marker", "SoC software TB summary:")
        passed = (
            summary_marker in sim_output
            and "RESULT: PASS" in sim_output
            and "RESULT: FAIL" not in sim_output
        )
        report.update(
            ok=passed,
            result="PASS" if passed else "FAIL",
            reason=(
                (
                    "native toolchain unavailable; hash-verified split-host image "
                    "executed through its declared SoC RTL oracle contract"
                    if split_host_fallback else
                    "generated software image executed through its declared SoC RTL oracle contract"
                )
                if passed else "SoC software simulation did not produce required PASS markers"
            ),
        )
    report["simulator"] = "modelsim"
    report["workdir"] = _repo_relative(run_root)
    report["sim_tail"] = "\n".join(sim_output.splitlines()[-80:])
    _attach_sim_log(report, f"software_image_sim_{selector}")
    return report


def _rv32i_conformance_registry_entries(
    suite: dict, test: dict, manifest_path: Path
) -> tuple[dict, dict]:
    shared = suite["shared"]
    selected = rv32i_conformance.selector(test)
    manifest_relative = _repo_relative(manifest_path)
    image_entry = {
        "manifest": manifest_relative,
        "required_files": [
            test["descriptor"], test["source"], shared["support_source"],
            shared["testbench"], shared["linker_script"], shared["memory_map"],
        ],
        "manifest_markers": [
            '"schema": "frog.software_image.v1"',
            f'"selector": "{selected}"',
            f'"architecture": "{shared["architecture"]}"',
            '"symbol": "frog_test_signature"',
        ],
    }
    sim_entry = {
        "execution": "soc-simulation",
        "descriptor": test["descriptor"],
        "test_descriptor": test["descriptor"],
        "tb_package": "src/dv/rv_cpu/tb/soc_software_tb_pkg.sv",
        "testbench": shared["testbench"],
        "top": shared["top"],
        "contract_schema": rv32i_conformance.TEST_SCHEMA,
        "summary_marker": "RV32I conformance summary:",
        "descriptor_markers": [
            f'"schema": "{rv32i_conformance.TEST_SCHEMA}"',
            f'"id": "{test["id"]}"',
            '"oracle": "retire-reference-model',
        ],
    }
    return image_entry, sim_entry


def run_rv32i_conformance(
    level: str = "all",
    test_id: Optional[str] = None,
    dry_run: bool = False,
    toolchain_backend: str = "native",
) -> dict:
    try:
        suite = rv32i_conformance.load_suite(REPO_ROOT)
        selected_tests = rv32i_conformance.select_tests(suite, level, test_id)
    except ValueError as exc:
        return {
            "target": "rv32i_conformance", "level": level, "test": test_id,
            "dry_run": dry_run, "ok": False, "result": "FAIL",
            "reason": str(exc), "tests": [], "written": [],
        }

    memory_report = run_memory_map()
    checks = [{
        "path": suite["path"],
        "ok": True,
        "missing": [],
        "notes": [f"validated {len(suite['tests'])} focused descriptors"],
    }, _memory_map_check_item(memory_report)]
    for test in selected_tests:
        manifest = rv32i_conformance.manifest_for(test, suite["shared"])
        diagnostics = []
        try:
            model = memory_map.load_repo_model(REPO_ROOT)
            memory_map.validate_selector_manifest(
                manifest, model, source=test["descriptor"]
            )
        except memory_map.MemoryMapError as exc:
            diagnostics.append(exc.diagnostic())
        checks.append({
            "path": test["descriptor"],
            "ok": not diagnostics,
            "missing": [],
            "notes": [item["message"] for item in diagnostics],
        })

    report = {
        "target": "rv32i_conformance",
        "level": level,
        "test": test_id,
        "dry_run": dry_run,
        "toolchain_backend": toolchain_backend,
        "suite": suite["path"],
        "checks": checks,
        "memory_map": memory_report,
        "tests": [],
        "written": [],
        "ok": all(check["ok"] for check in checks),
        "result": "planned" if dry_run else "not-run",
        "reason": "",
    }
    if not report["ok"] or dry_run:
        report["tests"] = [{
            "id": test["id"],
            "level": test["regression_level"],
            "descriptor": test["descriptor"],
            "result": "planned" if report["ok"] else "not-run",
        } for test in selected_tests]
        report["reason"] = (
            "dry-run validated every selected descriptor and generated-image plan; no tools ran"
            if report["ok"] else "conformance suite source-contract validation failed"
        )
        return report

    for test in selected_tests:
        manifest_path = rv32i_conformance.materialize_manifest(
            REPO_ROOT, test, suite["shared"]
        )
        report["written"].append(_repo_relative(manifest_path))
        selected = rv32i_conformance.selector(test)
        image_entry, sim_entry = _rv32i_conformance_registry_entries(
            suite, test, manifest_path
        )
        SOFTWARE_IMAGE_SELECTORS[selected] = image_entry
        SOFTWARE_IMAGE_SIM_SELECTORS[selected] = sim_entry
        try:
            child = run_software_image_sim(
                selected,
                dry_run=False,
                toolchain_backend=toolchain_backend,
            )
        finally:
            SOFTWARE_IMAGE_SIM_SELECTORS.pop(selected, None)
            SOFTWARE_IMAGE_SELECTORS.pop(selected, None)
        child["id"] = test["id"]
        child["level"] = test["regression_level"]
        child["descriptor"] = test["descriptor"]
        report["tests"].append(child)
        if not child.get("ok"):
            report["ok"] = False
            report["result"] = "FAIL"
            report["reason"] = f"focused conformance test failed: {test['id']}"
            break

    if report["ok"]:
        report["result"] = "PASS"
        report["reason"] = f"{len(report['tests'])} focused conformance tests passed"
    return report

def _render_rv32i_conformance_text(report: dict) -> str:
    lines = [
        "RV32I conformance summary:",
        f"  level: {report.get('level')}",
        f"  toolchain backend: {report.get('toolchain_backend', 'native')}",
        f"  tests: {len(report.get('tests', []))}",
    ]
    for test in report.get("tests", []):
        lines.append(
            f"  - {test.get('id', 'unknown')} "
            f"({test.get('level', 'unknown')}): {test.get('result', 'unknown')}"
        )
    if report.get("reason"):
        lines.append(f"  reason: {report['reason']}")
    if report.get("dry_run"):
        lines.append("RESULT: planned")
    else:
        lines.append("RESULT: PASS" if report.get("ok") else "RESULT: FAIL")
    return _human_output("FROG RV32I conformance", report, "\n".join(lines))


def _rv32i_conformance_parser(action: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=f"frog-build {action}",
        description="Validate or run focused RV32I conformance programs.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "-level", "--level", choices=(*rv32i_conformance.LEVELS, "all"),
        default="all",
    )
    parser.add_argument("-test", "--test", dest="test_id")
    parser.add_argument(
        "-software_toolchain", "--software-toolchain",
        choices=software_image.TOOLCHAIN_BACKENDS, default="native",
    )
    parser.add_argument("-dry_run", "--dry-run", action="store_true", dest="dry_run")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json")
    return parser


def run_rv32i_smoke(dry_run: bool = False) -> dict:
    """Run the committed directed RV32I smoke through ModelSim when available."""
    smoke_dir = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke" / "rv32i"
    gen_program = smoke_dir / "gen_program.py"
    tb_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "tb"
    tb_if_path = tb_root / "rv_cpu_tb_if.sv"
    tb_pkg_path = tb_root / "rv_cpu_tb_pkg.sv"
    tb_path = smoke_dir / "tb_rv32i_smoke.sv"
    descriptor = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke" / "rv32i-smoke.dv.json"

    checks = [
        _check_file_markers(
            _repo_relative(gen_program),
            ['"arith"', '"branch"', '"jump"', '"load_store"', "program.hex"],
        ),
        _check_file_markers(
            _repo_relative(tb_if_path),
            ["interface rv_cpu_tb_if", "retire_Q104H", "load_use_hazard_Q102H"],
        ),
        _check_file_markers(
            _repo_relative(tb_pkg_path),
            [
                "class rv_cpu_env",
                "class rv_cpu_agent",
                "class rv_cpu_bfm",
                "class rv_cpu_driver",
                "class rv_cpu_monitor",
                "class rv_cpu_scoreboard",
                "class rv_cpu_retirement_tracker",
                "class rv_cpu_reference_model_hook",
            ],
        ),
        _check_file_markers(
            _repo_relative(tb_path),
            ["module tb_rv32i_smoke", "rv_cpu_tb_config", "rv_cpu_env", "env.run()"],
        ),
        _check_file_markers(
            _repo_relative(descriptor),
            [
                '"schema": "frog.dv_smoke.v0"',
                '"selector": "rv32i-smoke"',
                "arith",
                "branch",
                "jump",
                "load_store",
            ],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)

    report: dict = {
        "target": "rv32i_smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run requested" if dry_run else "static smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = _MODELSIM_PATH_REASON
        return report

    gen = _run_command([sys.executable, str(gen_program)], smoke_dir)
    report["commands"].append(gen)
    if not gen["ok"]:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = "gen_program.py failed"
        return report

    work_root = REPO_ROOT / "workdir" / "rv32i-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    cpu_sources = [
        "rv_pkg.sv",
        "rv_regfile.sv",
        "rv_ctrl.sv",
        "rv_if.sv",
        "rv_dec.sv",
        "rv_exe.sv",
        "rv_ma.sv",
        "rv_wb.sv",
        "rv_cpu.sv",
        "rv_csr.sv",
        "rv_imem.sv",
        "rv_dmem_ram.sv",
        "rv_mmio.sv",
        "rv_ls.sv",
        "rv_memory_subsystem.sv",
    ]
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    vga_sources = [
        "rv_vga_text_ram.sv", "rv_vga_text_mem_wrap.sv",
        "rv_vga_font_ram.sv", "rv_vga_font_mem_wrap.sv",
        "rv_vga_sync_gen.sv", "rv_graphics_engine.sv", "rv_vga_subsystem.sv",
    ]
    vga_root = rtl_cpu / "rv_vga_subsystem"
    uart_root = REPO_ROOT / "src" / "rtl" / "uart_ctrl"
    vlog_files = (
        [str(rtl_cpu / "rv_pkg.sv"), str(uart_root / "uart_ctrl_pkg.sv")]
        + [str(rtl_cpu / name) for name in cpu_sources if name != "rv_pkg.sv"]
        + [
            str(REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / name)
            for name in ("ps2_keyboard_rx.sv", "ps2_keyboard.sv")
        ]
        + [str(vga_root / name) for name in vga_sources]
        + [str(uart_root / name) for name in
           ("uart_ctrl_rx.sv", "uart_ctrl_tx.sv", "uart_application_input.sv")]
        + [
        str(tb_if_path),
        str(tb_pkg_path),
        str(tb_path),
        ]
    )

    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            *vlog_files,
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-lib",
            "work",
            "tb_rv32i_smoke",
            f"+PROGRAM_HEX={smoke_dir / 'program.hex'}",
            "-do",
            "run -all; quit -f",
        ],
    ]

    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        cwd = work_root if index == 2 else REPO_ROOT
        timeout = 120 if index == 2 else 60
        result = _run_command(command, cwd, timeout=timeout)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = sim_ok and ("RESULT: PASS" in sim_output) and ("RESULT: FAIL" not in sim_output)
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_rv32i_smoke completed" if passed else "simulation failed or RESULT: PASS missing"
    )
    # Keep a short tail for the text renderer
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "rv32i_smoke")
    return report


def run_mmio_smoke(dry_run: bool = False) -> dict:
    """Run the committed directed MMIO component smoke with ModelSim/Questa."""
    smoke_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke"
    tb_path = smoke_root / "tb_mmio_smoke.sv"
    descriptor = smoke_root / "mmio-register-smoke.dv.json"
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    vga_root = rtl_cpu / "rv_vga_subsystem"
    vga_sources = [
        "rv_vga_text_ram.sv", "rv_vga_text_mem_wrap.sv",
        "rv_vga_font_ram.sv", "rv_vga_font_mem_wrap.sv",
        "rv_vga_sync_gen.sv", "rv_graphics_engine.sv", "rv_vga_subsystem.sv",
    ]
    pkg_path = rtl_cpu / "rv_pkg.sv"
    mmio_path = rtl_cpu / "rv_mmio.sv"

    checks = [
        _check_file_markers(
            _repo_relative(tb_path),
            [
                "module tb_mmio_smoke",
                "MMIO_HEX0_OFFSET",
                "MMIO_LEDR_OFFSET",
                "MMIO_SW_OFFSET",
                "MMIO_KEY_OFFSET",
                "ready_Q103H",
                "MMIO TB summary:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(descriptor),
            [
                '"selector": "mmio-register-smoke"',
                '"builder_action": "-mmio_smoke"',
                '"testbench": "src/dv/rv_cpu/smoke/tb_mmio_smoke.sv"',
                '"result": "planned"',
                '"simulation": "not-run"',
            ],
        ),
        _check_file_markers(
            _repo_relative(mmio_path),
            ["module rv_mmio", "MMIO_HEX_WR_MASK", "MMIO_LEDR_WR_MASK"],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "mmio_smoke",
        "selector": "mmio-register-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated MMIO sources and command contract; simulation did not run"
            if dry_run
            else "static MMIO smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -mmio_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "mmio-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            str(pkg_path),
            str(mmio_path),
            str(REPO_ROOT / "src/fpga/rv_cpu/de10_lite/frog_joystick_sampler.sv"),
            str(REPO_ROOT / "src/fpga/rv_cpu/de10_lite/frog_joystick_button.sv"),
            str(tb_path),
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-work",
            str(work_lib),
            "tb_mmio_smoke",
            "-do",
            "run -all; quit -f",
        ],
    ]

    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        timeout = 120 if index == 2 else 60
        result = _run_command(command, REPO_ROOT, timeout=timeout)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = (
        sim_ok
        and "MMIO TB summary:" in sim_output
        and "RESULT: PASS" in sim_output
        and "RESULT: FAIL" not in sim_output
    )
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_mmio_smoke completed"
        if passed
        else "MMIO simulation failed or required PASS markers were missing"
    )
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "mmio_smoke")
    return report


def run_csr_smoke(dry_run: bool = False) -> dict:
    """Run the focused machine CSR, illegal-trap, and mret component smoke."""
    smoke_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke"
    tb_path = smoke_root / "tb_csr_smoke.sv"
    descriptor = smoke_root / "csr-trap-smoke.dv.json"
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    pkg_path = rtl_cpu / "rv_pkg.sv"
    csr_path = rtl_cpu / "rv_csr.sv"

    checks = [
        _check_file_markers(
            _repo_relative(tb_path),
            [
                "module tb_csr_smoke",
                "CSR_OP_WRITE",
                "CSR_OP_SET",
                "CSR_OP_CLEAR",
                "CSR_MCAUSE_ILLEGAL_INSTRUCTION",
                "mret-redirect",
                "CSR TB summary:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(descriptor),
            [
                '"selector": "csr-trap-smoke"',
                '"builder_action": "-csr_smoke"',
                '"testbench": "src/dv/rv_cpu/smoke/tb_csr_smoke.sv"',
                '"result": "planned"',
                '"simulation": "not-run"',
            ],
        ),
        _check_file_markers(
            _repo_relative(csr_path),
            ["module rv_csr", "csr_access_illegal_Q102H", "DFF_RST_VAL"],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "csr_smoke",
        "selector": "csr-trap-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated CSR sources and command contract; simulation did not run"
            if dry_run
            else "static CSR smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -csr_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "csr-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            str(pkg_path),
            str(csr_path),
            str(tb_path),
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-work",
            str(work_lib),
            "tb_csr_smoke",
            "-do",
            "run -all; quit -f",
        ],
    ]

    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        result = _run_command(command, REPO_ROOT, timeout=120 if index == 2 else 60)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = (
        sim_ok
        and "CSR TB summary:" in sim_output
        and "RESULT: PASS" in sim_output
        and "RESULT: FAIL" not in sim_output
    )
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_csr_smoke completed"
        if passed
        else "CSR simulation failed or required PASS markers were missing"
    )
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "csr_smoke")
    return report


def run_regfile_smoke(dry_run: bool = False) -> dict:
    """Run focused x0, bypass, reset, and unknown-address register-file coverage."""
    smoke_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke"
    tb_path = smoke_root / "tb_regfile_smoke.sv"
    descriptor = smoke_root / "regfile-structure-smoke.dv.json"
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    pkg_path = rtl_cpu / "rv_pkg.sv"
    regfile_path = rtl_cpu / "rv_regfile.sv"

    checks = [
        _check_file_markers(
            _repo_relative(tb_path),
            [
                "module tb_regfile_smoke",
                "all-addresses-bypass",
                "collision-bypass",
                "back-to-back",
                "reset-write-suppression",
                "x-address-no-mutation",
                "Regfile TB summary:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(descriptor),
            [
                '"selector": "regfile-structure-smoke"',
                '"builder_action": "-regfile_smoke"',
                '"testbench": "src/dv/rv_cpu/smoke/tb_regfile_smoke.sv"',
                '"result": "planned"',
                '"simulation": "not-run"',
            ],
        ),
        _check_file_markers(
            _repo_relative(regfile_path),
            ["module rv_regfile", "DFF_MEM_RST", "=== REG_ADDR", "regfile_x0_zero"],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "regfile_smoke",
        "selector": "regfile-structure-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated register-file sources and command contract; simulation did not run"
            if dry_run
            else "static register-file smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -regfile_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "regfile-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            str(pkg_path),
            str(regfile_path),
            str(tb_path),
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-work",
            str(work_lib),
            "tb_regfile_smoke",
            "-do",
            "run -all; quit -f",
        ],
    ]
    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        result = _run_command(command, REPO_ROOT, timeout=120 if index == 2 else 60)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = (
        sim_ok
        and "Regfile TB summary:" in sim_output
        and "RESULT: PASS" in sim_output
        and "RESULT: FAIL" not in sim_output
    )
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_regfile_smoke completed"
        if passed
        else "register-file simulation failed or required PASS markers were missing"
    )
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "regfile_smoke")
    return report


def run_ps2_smoke(dry_run: bool = False) -> dict:
    """Run the committed PS/2 serial, FIFO, MMIO, and error smoke."""
    dv_root = REPO_ROOT / "src" / "dv" / "ps2_keyboard"
    tb_path = dv_root / "tb" / "tb_ps2_keyboard_smoke.sv"
    descriptor = dv_root / "ps2-keyboard-smoke.dv.json"
    rtl_root = REPO_ROOT / "src" / "rtl"
    rtl_cpu = rtl_root / "rv_cpu"
    ps2_root = rtl_root / "ps2_keyboard"
    paths = {
        "pkg": rtl_cpu / "rv_pkg.sv",
        "rx": ps2_root / "ps2_keyboard_rx.sv",
        "fifo": ps2_root / "ps2_keyboard.sv",
        "mmio": rtl_cpu / "rv_mmio.sv",
        "tb": tb_path,
        "descriptor": descriptor,
    }

    checks = [
        _check_file_markers(
            _repo_relative(paths["rx"]),
            [
                "module ps2_keyboard_rx",
                "ps2_clk_falling",
                "scan_code_valid",
                "parity_error",
                "frame_error",
            ],
        ),
        _check_file_markers(
            _repo_relative(paths["fifo"]),
            [
                "module ps2_keyboard",
                "PS2_FIFO_DEPTH",
                "t_ps2_fifo_entry",
                "overflow_seen",
                "control_pulses.clear_fifo",
            ],
        ),
        _check_file_markers(
            _repo_relative(paths["mmio"]),
            [
                "MMIO_PS2_DATA_OFFSET",
                "MMIO_PS2_STATUS_OFFSET",
                "MMIO_PS2_CONTROL_OFFSET",
                "ps2_pop",
                "ps2_pulses.clear_errors",
            ],
        ),
        _check_file_markers(
            _repo_relative(paths["tb"]),
            [
                "module tb_ps2_keyboard_smoke",
                "drive_ps2_frame",
                "check_error_entries",
                "check_overflow_and_disable",
                "PS2 TB summary:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(paths["descriptor"]),
            [
                '"selector": "ps2-keyboard-smoke"',
                '"builder_action": "-ps2_smoke"',
                '"testbench": "src/dv/ps2_keyboard/tb/tb_ps2_keyboard_smoke.sv"',
                '"result": "planned"',
                '"simulation": "not-run"',
            ],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "ps2_smoke",
        "selector": "ps2-keyboard-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated PS/2 sources and command contract; simulation did not run"
            if dry_run
            else "static PS/2 smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -ps2_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "ps2-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    vlog_files = [
        str(paths["pkg"]),
        str(paths["rx"]),
        str(paths["fifo"]),
        str(paths["mmio"]),
        str(paths["tb"]),
    ]
    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{rtl_root}",
            f"+incdir+{rtl_root / 'common'}",
            *vlog_files,
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-work",
            str(work_lib),
            "tb_ps2_keyboard_smoke",
            "-do",
            "run -all; quit -f",
        ],
    ]

    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        timeout = 120 if index == 2 else 60
        result = _run_command(command, REPO_ROOT, timeout=timeout)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = (
        sim_ok
        and "PS2 TB summary:" in sim_output
        and "RESULT: PASS" in sim_output
        and "RESULT: FAIL" not in sim_output
    )
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_ps2_keyboard_smoke completed"
        if passed
        else "PS/2 simulation failed or required PASS markers were missing"
    )
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "ps2_smoke")
    return report


def run_vga_smoke(dry_run: bool = False) -> dict:
    """Run the committed VGA memory, pixel, and timing smoke."""
    smoke_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke"
    tb_path = smoke_root / "tb_vga_smoke.sv"
    descriptor = smoke_root / "vga-display-smoke.dv.json"
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    vga_root = rtl_cpu / "rv_vga_subsystem"
    vga_sources = [
        "rv_vga_text_ram.sv",
        "rv_vga_text_mem_wrap.sv",
        "rv_vga_font_ram.sv",
        "rv_vga_font_mem_wrap.sv",
        "rv_vga_sync_gen.sv",
        "rv_graphics_engine.sv",
        "rv_vga_subsystem.sv",
    ]

    checks = [
        _check_file_markers(
            _repo_relative(tb_path),
            [
                "module tb_vga_smoke",
                "FROG_VGA_TEXT_BASE_ADDR",
                "FROG_VGA_FONT_BASE_ADDR",
                "MMIO_VGA_STATUS_OFFSET",
                "VGA TB summary:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(descriptor),
            [
                '"selector": "vga-display-smoke"',
                '"builder_action": "-vga_smoke"',
                '"testbench": "src/dv/rv_cpu/smoke/tb_vga_smoke.sv"',
                '"result": "planned"',
                '"simulation": "not-run"',
            ],
        ),
        _check_file_markers(
            _repo_relative(vga_root / "rv_vga_subsystem.sv"),
            ["module rv_vga_subsystem", "rv_vga_sync_gen", "rv_graphics_engine"],
        ),
        _check_file_markers(
            _repo_relative(rtl_cpu / "rv_memory_subsystem.sv"),
            ["rv_vga_subsystem", "vga_text_req_Q103H", "vga_font_req_Q103H"],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "vga_smoke",
        "selector": "vga-display-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated VGA sources and command contract; simulation did not run"
            if dry_run
            else "static VGA smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -vga_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "vga-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)

    cpu_sources = [
        "rv_imem.sv",
        "rv_dmem_ram.sv",
        "rv_mmio.sv",
        "rv_ls.sv",
    ]
    uart_root = REPO_ROOT / "src" / "rtl" / "uart_ctrl"
    vlog_files = (
        [str(rtl_cpu / "rv_pkg.sv"), str(uart_root / "uart_ctrl_pkg.sv")]
        + [str(rtl_cpu / name) for name in cpu_sources]
        + [
            str(REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / name)
            for name in ("ps2_keyboard_rx.sv", "ps2_keyboard.sv")
        ]
        + [str(vga_root / name) for name in vga_sources]
        + [str(uart_root / name) for name in
           ("uart_ctrl_rx.sv", "uart_ctrl_tx.sv", "uart_application_input.sv")]
        + [str(rtl_cpu / "rv_memory_subsystem.sv"), str(tb_path)]
    )
    commands = [
        [vlib, str(work_lib)],
        [
            vlog,
            "-sv",
            "-work",
            str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            *vlog_files,
        ],
        [
            vsim,
            "-c",
            "-quiet",
            "-lib",
            "work",
            "tb_vga_smoke",
            "-do",
            "run -all; quit -f",
        ],
    ]

    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        timeout = 180 if index == 2 else 60
        command_cwd = work_root if index == 2 else REPO_ROOT
        result = _run_command(command, command_cwd, timeout=timeout)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break

    report["workdir"] = _repo_relative(work_root)
    report["simulator"] = "modelsim"
    passed = (
        sim_ok
        and "VGA TB summary:" in sim_output
        and "RESULT: PASS" in sim_output
        and "RESULT: FAIL" not in sim_output
    )
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = (
        "directed tb_vga_smoke completed"
        if passed
        else "VGA simulation failed or required PASS markers were missing"
    )
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "vga_smoke")
    return report


def run_uart_host_smoke(dry_run: bool = False) -> dict:
    """Run directed UART packet monitor/checker coverage with ModelSim/Questa."""
    dv_root = REPO_ROOT / "src" / "dv" / "uart_ctrl"
    tb_root = dv_root / "tb"
    rtl_root = REPO_ROOT / "src" / "rtl"
    uart_root = rtl_root / "uart_ctrl"
    paths = {
        "descriptor": dv_root / "uart-host-smoke.dv.json",
        "monitor": tb_root / "uart_ctrl_monitor.sv",
        "checker": tb_root / "uart_ctrl_checker.sv",
        "tb": tb_root / "tb_uart_host_smoke.sv",
        "pkg": uart_root / "uart_ctrl_pkg.sv",
        "rx": uart_root / "uart_ctrl_rx.sv",
        "tx": uart_root / "uart_ctrl_tx.sv",
        "application_input": uart_root / "uart_application_input.sv",
        "packet_rx": uart_root / "uart_ctrl_packet_rx.sv",
        "packet_tx": uart_root / "uart_ctrl_packet_tx.sv",
        "uart_ctrl": uart_root / "uart_ctrl.sv",
        "rv_pkg": rtl_root / "rv_cpu" / "rv_pkg.sv",
        "debug_ctrl": rtl_root / "rv_cpu" / "rv_uart_host_ctrl.sv",
    }
    checks = [
        _check_file_markers(_repo_relative(paths["descriptor"]), [
            '"selector": "uart-host-smoke"',
            '"builder_action": "-uart_host_smoke"',
            '"uart_ctrl_monitor"',
            '"uart_ctrl_checker"',
            '"simulation": "not-run"',
        ]),
        _check_file_markers(_repo_relative(paths["tb"]), [
            "module tb_uart_host_smoke",
            "UART_CTRL_CMD_PING",
            "UART_CTRL_CMD_READ_BURST",
            "UART_CTRL_CMD_WRITE_BURST",
            "UART_CTRL_STATUS_CRC_ERROR",
            "u_rv_uart_host_ctrl",
            "complete_memory",
            "send_serial_burst_read",
            "check_application_input_path",
            "application_input_pass_count",
            "UART host TB summary:",
            "RESULT: PASS",
        ]),
        _check_file_markers(_repo_relative(paths["monitor"]), [
            "module uart_ctrl_monitor", "expected_cmd", "observed_count",
        ]),
        _check_file_markers(_repo_relative(paths["checker"]), [
            "module uart_ctrl_checker", "expected_valid", "fail_count",
        ]),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "uart_host_smoke",
        "selector": "uart-host-smoke",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "not-run",
        "reason": "",
        "workdir": "",
        "commands": [],
    }

    if dry_run or not static_ok:
        report["result"] = "planned" if dry_run and static_ok else "FAIL"
        report["reason"] = (
            "dry-run validated UART host/control sources and command contract; simulation did not run"
            if dry_run else "static UART host/control smoke sources failed marker checks"
        )
        report["ok"] = static_ok and dry_run
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    vsim = shutil.which("vsim")
    if not vlib or not vlog or not vsim:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim/Questa tools vlib/vlog/vsim not found on PATH; "
            "run -uart_host_smoke on a local or self-hosted simulator runner"
        )
        return report

    work_root = REPO_ROOT / "workdir" / "uart-host-smoke"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)
    commands = [
        [vlib, str(work_lib)],
        [
            vlog, "-sv", "-work", str(work_lib),
            f"+incdir+{rtl_root}", f"+incdir+{rtl_root / 'common'}",
            str(paths["rv_pkg"]), str(paths["pkg"]),
            str(paths["rx"]), str(paths["tx"]),
            str(paths["application_input"]),
            str(paths["packet_rx"]), str(paths["packet_tx"]),
            str(paths["uart_ctrl"]), str(paths["debug_ctrl"]),
            str(paths["monitor"]), str(paths["checker"]), str(paths["tb"]),
        ],
        [vsim, "-c", "-quiet", "-lib", "work",
         "tb_uart_host_smoke", "-do", "run -all; quit -f"],
    ]
    sim_ok = True
    sim_output = ""
    for index, command in enumerate(commands):
        command_cwd = work_root if index == 2 else REPO_ROOT
        result = _run_command(command, command_cwd, timeout=120 if index == 2 else 60)
        report["commands"].append(result)
        sim_output += result.get("output", "")
        if not result["ok"]:
            sim_ok = False
            break
    report["workdir"] = _repo_relative(work_root)
    log_path = work_root / "uart-host-smoke.log"
    log_path.write_text(sim_output, encoding="utf-8")
    report["log"] = _repo_relative(log_path)
    report["simulator"] = "modelsim"
    passed = (sim_ok and "UART host TB summary:" in sim_output and
              "RESULT: PASS" in sim_output and "RESULT: FAIL" not in sim_output)
    report["ok"] = passed
    report["result"] = "PASS" if passed else "FAIL"
    report["reason"] = ("directed tb_uart_host_smoke completed" if passed else
                        "UART host/control simulation failed or PASS markers were missing")
    report["sim_tail"] = "\n".join(sim_output.strip().splitlines()[-80:])
    _attach_sim_log(report, "uart_host_smoke")
    return report


REGRESSION_ACTIONS = {
    "-dv_compile",
    "-mmio_smoke",
    "-csr_smoke",
    "-regfile_smoke",
    "-ps2_smoke",
    "-vga_smoke",
    "-uart_host_smoke",
    "-rv32i_smoke",
    "-rv32i_conformance",
    "-software_image_sim",
}


def _load_regression_manifest() -> dict:
    manifest_path = REPO_ROOT / "cfg" / "ci" / "dv_regressions.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read regression manifest {manifest_path}: {exc}") from exc

    if manifest.get("schema") != "frog.dv_regressions.v1":
        raise ValueError("cfg/ci/dv_regressions.json must use frog.dv_regressions.v1")
    if not isinstance(manifest.get("levels"), dict):
        raise ValueError("cfg/ci/dv_regressions.json must define a levels object")
    return manifest


def _regression_tests_for_level(manifest: dict, level: str) -> List[dict]:
    levels = manifest["levels"]
    if level not in rv32i_conformance.LEVELS or level not in levels:
        raise ValueError("supported regression levels: level0, level1, level2")

    selected: List[dict] = []
    active = set()

    def append_level(selected_level: str) -> None:
        if selected_level in active:
            raise ValueError(f"cyclic regression include: {selected_level}")
        level_config = levels.get(selected_level)
        if not isinstance(level_config, dict):
            raise ValueError(f"regression level {selected_level} must be an object")
        active.add(selected_level)
        for included_level in level_config.get("includes", []):
            append_level(included_level)
        active.remove(selected_level)
        selected.extend(level_config.get("tests", []))

    append_level(level)
    labels = set()
    for test in selected:
        required = {
            "label", "selector", "builder_action", "args", "runner",
            "timeout_seconds", "required_log_markers", "failure_triage",
        }
        missing = sorted(required - set(test))
        if missing:
            raise ValueError(
                f"regression test is missing fields {', '.join(missing)}: {test}"
            )
        if test["label"] in labels:
            raise ValueError(f"duplicate regression test label: {test['label']}")
        if test["builder_action"] not in REGRESSION_ACTIONS:
            raise ValueError(
                f"unsupported regression builder action: {test['builder_action']}"
            )
        if not isinstance(test["failure_triage"], str) or not test[
            "failure_triage"
        ].strip():
            raise ValueError(
                f"regression test {test['label']} must define failure_triage"
            )
        if "seed" in test and not isinstance(test["seed"], (int, str)):
            raise ValueError(
                f"regression test {test['label']} seed must be an integer or string"
            )
        labels.add(test["label"])
    return selected


def _regression_output_root(manifest: dict) -> Path:
    reporting = manifest.get("reporting")
    if not isinstance(reporting, dict):
        raise ValueError("regression manifest must define a reporting object")
    configured_root = reporting.get("output_root")
    if not isinstance(configured_root, str) or not configured_root:
        raise ValueError("regression reporting.output_root must be a non-empty path")

    relative_root = Path(configured_root)
    if relative_root.is_absolute():
        raise ValueError("regression reporting.output_root must be repository-relative")
    output_root = (REPO_ROOT / relative_root).resolve()
    workdir_root = (REPO_ROOT / "workdir").resolve()
    if output_root != workdir_root and workdir_root not in output_root.parents:
        raise ValueError("regression reporting.output_root must stay under workdir/")
    return output_root


def _regression_failure_reason(test: dict) -> str:
    if test.get("timeout"):
        return f"timed out after {test['timeout_seconds']} seconds"
    for line in test.get("failure_summary", []):
        normalized = line.strip().lstrip("#").strip()
        if normalized.lower().startswith(("reason:", "error:", "** error")):
            reason = (
                normalized.split(":", 1)[1].strip()
                if ":" in normalized
                else normalized
            )
            return _normalize_diagnostic_text(reason)
    if test.get("returncode") not in (0, None):
        return f"command exited with code {test['returncode']}"
    if test.get("missing_log_markers"):
        return "required log markers were missing"
    return "test action reported failure"


def _regression_next_debug_surface(test: dict, reason: str) -> str:
    """Prefer environment recovery over functional triage when identifiable."""
    normalized = reason.lower()
    simulator_terms = ("modelsim", "questa", "vlib", "vlog", "vsim")
    if "path" in normalized and any(
        term in normalized for term in simulator_terms
    ):
        return (
            "Verify the ModelSim/Questa installation and that vlib, vlog, and "
            "vsim resolve on PATH, then rerun the failing test."
        )
    if "path" in normalized and (
        "risc-v" in normalized
        or "toolchain" in normalized
        or "elf-gcc" in normalized
    ):
        return (
            "Verify the RISC-V GCC toolchain installation and that the required "
            "*-elf tools resolve on PATH, then rerun the failing test."
        )
    return test["next_debug_surface"]


def _render_regression_summary_markdown(report: dict) -> str:
    counts = report["counts"]
    lines = [
        f"# FROG Regression Summary: {report['level']}",
        "",
        f"- **Result:** {report['result']}",
        f"- **Selected tests:** {counts['selected']}",
        f"- **Executed:** {counts['executed']}",
        f"- **Contract validated:** {counts['validated']}",
        f"- **Planned:** {counts['planned']}",
        f"- **Passed:** {counts['passed']}",
        f"- **Failed:** {counts['failed']}",
        f"- **Not run after fail-fast:** {counts['not_run']}",
        f"- **Manifest/config:** `{report['manifest']}`",
        "",
        "## Tests",
        "",
        "| Test | Selector | Result | Log |",
        "| --- | --- | --- | --- |",
    ]
    for test in report["tests"]:
        log = f"`{test['log']}`" if test.get("log") else "-"
        lines.append(
            f"| `{test['label']}` | `{test['selector']}` | "
            f"{test['result']} | {log} |"
        )

    failure = report.get("failure")
    if failure:
        software_image = failure.get("software_image") or "not applicable"
        seed = (
            "not configured"
            if failure.get("seed") is None
            else str(failure["seed"])
        )
        lines.extend([
            "",
            "## Failure Diagnostics",
            "",
            f"- **Failing test:** `{failure['test']}`",
            f"- **Selector:** `{failure['selector']}`",
            f"- **Software image:** `{software_image}`",
            f"- **Seed:** {seed}",
            f"- **Configuration:** `{failure['config']}`",
            f"- **Reason:** {failure['reason']}",
            f"- **Command:** `{failure['command_text']}`",
            f"- **Log:** `{failure['log']}`",
            f"- **Next debug surface:** {failure['next_debug_surface']}",
            "- **Preserved artifacts:** "
            + ", ".join(f"`{path}`" for path in failure["artifacts"]),
        ])
        if failure.get("failure_summary"):
            lines.extend(["", "### Extracted Failure Lines", "", "```text"])
            lines.extend(failure["failure_summary"])
            lines.append("```")
    if report.get("not_run_labels"):
        lines.extend([
            "",
            "## Not Run After Fail-Fast",
            "",
            *[f"- `{label}`" for label in report["not_run_labels"]],
        ])
    return "\n".join(lines) + "\n"


def _write_regression_summary(report: dict, output_root: Path) -> dict:
    output_root.mkdir(parents=True, exist_ok=True)
    json_path = output_root / "summary.json"
    markdown_path = output_root / "summary.md"
    paths = {
        "summary_json": _repo_relative(json_path),
        "summary_markdown": _repo_relative(markdown_path),
    }
    report.update(paths)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(
        _render_regression_summary_markdown(report), encoding="utf-8"
    )
    _register_current_paths(report, json_path, markdown_path)
    return paths


def run_regression(level: str, label: Optional[str] = None,
                   dry_run: bool = False,
                   toolchain_backend: str = "native") -> dict:
    if toolchain_backend not in software_image.TOOLCHAIN_BACKENDS:
        return {
            "target": "regression", "level": level, "label": label,
            "dry_run": dry_run, "toolchain_backend": toolchain_backend,
            "tests": [], "ok": False, "result": "FAIL",
            "error": f"unsupported software toolchain backend '{toolchain_backend}'",
        }
    try:
        manifest = _load_regression_manifest()
        tests = _regression_tests_for_level(manifest, level)
        configured_output_root = _regression_output_root(manifest)
    except ValueError as exc:
        return {
            "target": "regression", "level": level, "label": label,
            "dry_run": dry_run, "tests": [], "ok": False,
            "result": "FAIL", "error": str(exc),
        }

    if label:
        tests = [test for test in tests if test["label"] == label]
        if not tests:
            available = sorted(
                test["label"] for test in _regression_tests_for_level(manifest, level)
            )
            return {
                "target": "regression", "level": level, "label": label,
                "dry_run": dry_run, "tests": [], "ok": False,
                "result": "FAIL",
                "error": (
                    f"unknown test label '{label}' for {level}; available labels: "
                    + ", ".join(available)
                ),
            }

    results = []
    output_root = configured_output_root / level
    for test in tests:
        resolved_args = list(test["args"])
        if test["builder_action"] in (
            "-software_image_sim", "-rv32i_conformance"
        ):
            resolved_args.extend(("-software_toolchain", toolchain_backend))
        command = [
            sys.executable,
            str(REPO_ROOT / "tools" / "build" / "frog_builder.py"),
            test["builder_action"],
            *resolved_args,
        ]
        item = {
            "label": test["label"],
            "selector": test["selector"],
            "command": command,
            "runner": test["runner"],
            "timeout_seconds": test["timeout_seconds"],
            "required_log_markers": test["required_log_markers"],
            "builder_action": test["builder_action"],
            "args": resolved_args,
            "toolchain_backend": toolchain_backend,
            "software_image": (
                test["selector"]
                if test["builder_action"] == "-software_image_sim"
                else None
            ),
            "seed": test.get("seed"),
            "config": "cfg/ci/dv_regressions.json",
            "next_debug_surface": test["failure_triage"],
            "log": None,
            "result": "planned" if dry_run else "not-run",
            "ok": True if dry_run else False,
        }
        if dry_run:
            results.append(item)
            continue

        command_result = _run_command(
            command, REPO_ROOT, timeout=test["timeout_seconds"]
        )
        output = command_result.get("output", "")
        # Normalize once at the shared capture boundary so the persisted
        # per-test log, extracted failure lines, and summaries stay identical.
        plain_output = _normalize_diagnostic_output(_strip_ansi(output))
        log_path = output_root / f"{test['label']}.log"
        output_root.mkdir(parents=True, exist_ok=True)
        log_path.write_text(plain_output, encoding="utf-8")
        missing_markers = [
            marker
            for marker in test["required_log_markers"]
            if marker not in plain_output
        ]
        passed = command_result["ok"] and not missing_markers
        contract_validated = (
            passed
            and "RESULT: contract-pass" in test["required_log_markers"]
        )
        failure_summary: List[str] = []
        if not passed:
            for line in plain_output.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                lower = stripped.lower()
                if (
                    "tb summary:" in lower
                    or stripped.startswith("Errors:")
                    or stripped.startswith("error:")
                    or stripped.startswith("reason:")
                    or "** Error" in stripped
                    or stripped.startswith("RESULT:")
                ):
                    failure_summary.append(stripped)
            failure_summary = failure_summary[-8:]
        item.update({
            "log": _repo_relative(log_path),
            "returncode": command_result["returncode"],
            "timeout": command_result["timeout"],
            "missing_log_markers": missing_markers,
            "result": "validated" if contract_validated else ("PASS" if passed else "FAIL"),
            "ok": passed,
            "failure_summary": failure_summary,
            "output_tail": "\n".join(plain_output.strip().splitlines()[-20:]),
        })
        if not passed:
            artifacts = [item["log"]]
            if item["software_image"]:
                artifacts.append(
                    f"workdir/build/software_images/{item['software_image']}/"
                )
            reason = _regression_failure_reason(item)
            item["diagnostic"] = {
                "test": item["label"],
                "selector": item["selector"],
                "software_image": item["software_image"],
                "seed": item["seed"],
                "config": item["config"],
                "command": item["command"],
                "command_text": _format_command_for_log(item["command"]),
                "log": item["log"],
                "reason": reason,
                "next_debug_surface": _regression_next_debug_surface(
                    item, reason
                ),
                "artifacts": artifacts,
                "failure_summary": item["failure_summary"],
            }
        results.append(item)
        if not item["ok"]:
            break

    ok = all(item["ok"] for item in results) and len(results) == len(tests)
    executed = [
        test
        for test in results
        if test["result"] not in ("planned", "not-run", "validated")
    ]
    report = {
        "schema": "frog.regression_summary.v1",
        "target": "regression",
        "level": level,
        "label": label,
        "toolchain_backend": toolchain_backend,
        "dry_run": dry_run,
        "manifest": "cfg/ci/dv_regressions.json",
        "output_root": _repo_relative(configured_output_root),
        "tests": results,
        "counts": {
            "selected": len(tests),
            "executed": len(executed),
            "validated": sum(
                1 for test in results if test["result"] == "validated"
            ),
            "planned": sum(
                1 for test in results if test["result"] == "planned"
            ),
            "passed": sum(1 for test in executed if test.get("ok")),
            "failed": sum(1 for test in executed if not test.get("ok")),
            "not_run": len(tests) - len(results),
        },
        "not_run_labels": [
            test["label"] for test in tests[len(results):]
        ],
        "fail_fast": True,
        "failure": next(
            (test["diagnostic"] for test in results if test.get("diagnostic")),
            None,
        ),
        "ok": ok,
        "result": "planned" if dry_run and ok else ("PASS" if ok else "FAIL"),
    }
    if not dry_run:
        summary_lines = [
            f"FROG platform regression ({level})",
            f"result: {report['result']}",
            f"tests: {sum(1 for test in results if test.get('ok'))}/{len(results)}",
            "",
        ]
        for test in results:
            summary_lines.append(
                f"- {test['label']}: {test['result']}"
                + (f"  log={test['log']}" if test.get("log") else "")
            )
            if test.get("missing_log_markers"):
                summary_lines.append(
                    "  missing markers: "
                    + ", ".join(test["missing_log_markers"])
                )
            if not test.get("ok") and test.get("output_tail"):
                summary_lines.append("  output tail:")
                summary_lines.extend(
                    f"    {line}" for line in test["output_tail"].splitlines()
                )
        report.update(
            _write_builder_log(
                f"regression_{level}",
                "\n".join(summary_lines) + "\n",
            )
        )
        _write_regression_summary(report, output_root)
    return report


def run_dv_compile(dry_run: bool = False, run_simulator: bool = False) -> dict:
    """Validate CPU, UART, PS2, and SoC TB structures; optionally compile them."""
    tb_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "tb"
    smoke_tb = REPO_ROOT / "src" / "dv" / "rv_cpu" / "smoke" / "rv32i" / "tb_rv32i_smoke.sv"
    tb_if_path = tb_root / "rv_cpu_tb_if.sv"
    tb_pkg_path = tb_root / "rv_cpu_tb_pkg.sv"
    soc_tb_pkg_path = tb_root / "soc_software_tb_pkg.sv"
    soc_harness_path = tb_root / "soc_software_harness.sv"
    soc_test_root = REPO_ROOT / "src" / "dv" / "rv_cpu" / "tests"
    soc_tb_paths = {
        "mmio-basic": soc_test_root / "tb_soc_software_mmio_basic.sv",
        "illegal-trap-runtime": soc_test_root / "tb_soc_software_illegal_trap_runtime.sv",
        "vga-pixel-smoke": soc_test_root / "tb_soc_software_vga_pixel_smoke.sv",
        "console-demo": soc_test_root / "tb_soc_software_console_demo.sv",
        "uart-application-input":
            soc_test_root / "tb_soc_software_uart_application_input.sv",
    }
    regression_config = REPO_ROOT / "cfg" / "ci" / "dv_regressions.json"
    uart_tb_root = REPO_ROOT / "src" / "dv" / "uart_ctrl" / "tb"
    uart_monitor = uart_tb_root / "uart_ctrl_monitor.sv"
    uart_checker = uart_tb_root / "uart_ctrl_checker.sv"
    uart_smoke_tb = uart_tb_root / "tb_uart_host_smoke.sv"
    ps2_dv_root = REPO_ROOT / "src" / "dv" / "ps2_keyboard"
    ps2_smoke_tb = ps2_dv_root / "tb" / "tb_ps2_keyboard_smoke.sv"
    ps2_descriptor = ps2_dv_root / "ps2-keyboard-smoke.dv.json"
    checks = [
        _check_file_markers(
            _repo_relative(tb_if_path),
            ["interface rv_cpu_tb_if", "retire_Q104H", "host_mem_req"],
        ),
        _check_file_markers(
            _repo_relative(tb_pkg_path),
            [
                "class rv_cpu_env",
                "class rv_cpu_agent",
                "class rv_cpu_bfm",
                "class rv_cpu_driver",
                "class rv_cpu_monitor",
                "class rv_cpu_scoreboard",
                "class rv_cpu_retirement_tracker",
                "class rv_cpu_reference_model_hook",
                "RESULT: PASS",
                "RESULT: FAIL",
            ],
        ),
        _check_file_markers(
            _repo_relative(smoke_tb),
            ["module tb_rv32i_smoke", "rv_cpu_tb_config", "rv_cpu_env", "env.run()"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_pkg_path),
            ["package soc_software_tb_pkg", "soc_software_scoreboard", "signature_seen"],
        ),
        _check_file_markers(
            _repo_relative(soc_harness_path),
            ["module soc_software_harness", "prepare_image", "drive_console_sequence"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_paths["mmio-basic"]),
            ["module tb_soc_software_mmio_basic", "SoC software TB summary:", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_paths["illegal-trap-runtime"]),
            ["module tb_soc_software_illegal_trap_runtime", "SoC software TB summary:", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_paths["vga-pixel-smoke"]),
            ["module tb_soc_software_vga_pixel_smoke", "SoC software TB summary:", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_paths["console-demo"]),
            ["module tb_soc_software_console_demo", "SoC software TB summary:", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(soc_tb_paths["uart-application-input"]),
            [
                "module tb_soc_software_uart_application_input",
                "UART application-input evidence:",
                "RESULT: PASS",
            ],
        ),
        _check_file_markers(
            _repo_relative(uart_monitor),
            ["module uart_ctrl_monitor", "t_uart_ctrl_cmd", "observed_count"],
        ),
        _check_file_markers(
            _repo_relative(uart_checker),
            ["module uart_ctrl_checker", "expected_valid", "fail_count"],
        ),
        _check_file_markers(
            _repo_relative(uart_smoke_tb),
            ["module tb_uart_host_smoke", "u_rv_uart_host_ctrl", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(ps2_smoke_tb),
            ["module tb_ps2_keyboard_smoke", "drive_ps2_frame", "RESULT: PASS"],
        ),
        _check_file_markers(
            _repo_relative(ps2_descriptor),
            ['"selector": "ps2-keyboard-smoke"', '"builder_action": "-ps2_smoke"'],
        ),
        _check_file_markers(
            _repo_relative(regression_config),
            [
                '"schema": "frog.dv_regressions.v1"',
                '"level0"',
                '"level1"',
                '"level2"',
                '"selector": "rv32i-smoke"',
                '"builder_action": "-rv32i_smoke"',
                '"builder_action": "-uart_host_smoke"',
                '"builder_action": "-ps2_smoke"',
                '"builder_action": "-vga_smoke"',
                '"label": "mmio-basic-soc-software"',
                '"label": "vga-pixel-soc-software"',
                '"label": "console-demo-soc-software"',
                '"label": "uart-application-input-soc-software"',
            ],
        ),
    ]
    static_ok = all(check["ok"] for check in checks)
    report: dict = {
        "target": "dv_compile",
        "dry_run": dry_run,
        "checks": checks,
        "ok": static_ok,
        "simulator": "not-run",
        "result": "planned" if dry_run and static_ok else ("pass" if static_ok else "FAIL"),
        "reason": "",
        "workdir": "",
        "commands": [],
    }
    if dry_run or not static_ok or not run_simulator:
        report["reason"] = (
            "dry-run requested"
            if dry_run
            else "structured TB source-contract validation completed"
            if static_ok
            else "structured TB source-contract validation failed"
        )
        return report

    vlib = shutil.which("vlib")
    vlog = shutil.which("vlog")
    if not vlib or not vlog:
        report["ok"] = False
        report["result"] = "FAIL"
        report["reason"] = (
            "ModelSim tools vlib/vlog not found on PATH; rerun -dv_compile without "
            "-simulator for hosted-safe source validation or install ASE/Questa"
        )
        return report

    cpu_sources = [
        "rv_pkg.sv", "rv_regfile.sv", "rv_ctrl.sv", "rv_if.sv", "rv_dec.sv",
        "rv_exe.sv", "rv_csr.sv", "rv_ma.sv", "rv_wb.sv", "rv_cpu.sv", "rv_imem.sv",
        "rv_dmem_ram.sv", "rv_mmio.sv", "rv_ls.sv", "rv_memory_subsystem.sv",
    ]
    rtl_cpu = REPO_ROOT / "src" / "rtl" / "rv_cpu"
    vga_root = rtl_cpu / "rv_vga_subsystem"
    vga_sources = [
        "rv_vga_text_ram.sv",
        "rv_vga_text_mem_wrap.sv",
        "rv_vga_font_ram.sv",
        "rv_vga_font_mem_wrap.sv",
        "rv_vga_sync_gen.sv",
        "rv_graphics_engine.sv",
        "rv_vga_subsystem.sv",
    ]
    uart_rtl = REPO_ROOT / "src" / "rtl" / "uart_ctrl"
    uart_sources = [
        "uart_ctrl_pkg.sv", "uart_ctrl_rx.sv", "uart_ctrl_tx.sv",
        "uart_application_input.sv",
        "uart_ctrl_packet_rx.sv", "uart_ctrl_packet_tx.sv", "uart_ctrl.sv",
        "uart_ctrl_cr_mmio.sv", "uart_ctrl_standalone.sv",
    ]
    vlog_files = (
        [str(rtl_cpu / "rv_pkg.sv"), str(uart_rtl / "uart_ctrl_pkg.sv")]
        + [str(rtl_cpu / name) for name in cpu_sources if name != "rv_pkg.sv"]
        + [
            str(REPO_ROOT / "src" / "rtl" / "ps2_keyboard" / name)
            for name in ("ps2_keyboard_rx.sv", "ps2_keyboard.sv")
        ]
        + [str(vga_root / name) for name in vga_sources]
        + [str(uart_rtl / name) for name in uart_sources if name != "uart_ctrl_pkg.sv"]
        + [str(rtl_cpu / "rv_uart_host_ctrl.sv"), str(tb_if_path),
           str(tb_pkg_path), str(soc_tb_pkg_path), str(soc_harness_path),
           str(smoke_tb),
           *[str(path) for path in soc_tb_paths.values()],
           str(uart_monitor), str(uart_checker),
           str(uart_smoke_tb), str(ps2_smoke_tb)]
    )
    work_root = REPO_ROOT / "workdir" / "dv-compile"
    work_root.mkdir(parents=True, exist_ok=True)
    work_lib = work_root / "work"
    if work_lib.exists():
        shutil.rmtree(work_lib)
    commands = [
        [vlib, str(work_lib)],
        [
            vlog, "-sv", "-work", str(work_lib),
            f"+incdir+{REPO_ROOT / 'src' / 'rtl'}",
            f"+incdir+{REPO_ROOT / 'src' / 'rtl' / 'common'}",
            *vlog_files,
        ],
    ]
    for command in commands:
        result = _run_command(command, REPO_ROOT, timeout=60)
        report["commands"].append(result)
        if not result["ok"]:
            report["ok"] = False
            report["result"] = "FAIL"
            report["reason"] = "ModelSim structured TB compile failed"
            break
    else:
        report["ok"] = True
        report["simulator"] = "modelsim"
        report["result"] = "pass"
        report["reason"] = "structured CPU, UART, PS2, and SoC TBs compiled with ModelSim"
    report["workdir"] = _repo_relative(work_root)
    _attach_sim_log(report, "dv_compile")
    return report


def _append_log_links(lines: List[str], payload: dict) -> None:
    """Print a stable log path only with proof it is from this invocation."""
    if payload.get("dry_run"):
        return
    log_path = None
    if payload.get("log_stamped"):
        log_path = payload.get("log_latest") or payload.get("log_path")
    elif payload.get("written"):
        written = {_display_path(str(item)) for item in payload["written"]}
        candidate = payload.get("log") or payload.get("log_path")
        if candidate and _display_path(str(candidate)) in written:
            log_path = candidate
    if not log_path:
        return
    lines.append("")
    lines.append(_paint("Log:", _ANSI_BOLD) + f" {log_path}")


def _append_static_summary(lines: List[str], checks: List[dict], label: str = "static checks") -> None:
    passed = sum(1 for check in checks if check["ok"])
    failed_checks = [check for check in checks if not check["ok"]]
    lines.append(
        f"{label}: {passed}/{len(checks)} {_status_ok(not failed_checks)}"
    )
    if failed_checks:
        lines.append("static failures:")
        for check in failed_checks:
            lines.append(f"  - {check['path']}: {_status_ok(False)}")
            if check.get("missing"):
                lines.append("    missing markers: " + ", ".join(check["missing"]))
            for note in check.get("notes") or []:
                lines.append("    note: " + note)
    else:
        lines.append(_paint("  (all required markers present)", _ANSI_DIM))


def _append_error_summary(lines: List[str], report: dict) -> None:
    error_lines = list(report.get("error_lines") or [])
    if not error_lines and not report.get("ok", True):
        for command in report.get("commands") or []:
            if not command.get("ok", True):
                error_lines = _extract_sim_errors(command.get("output") or "")
                break
        if not error_lines and report.get("sim_tail"):
            error_lines = _extract_sim_errors(report["sim_tail"])
    if error_lines:
        lines.append("")
        lines.append(_paint("Errors:", _ANSI_BOLD, _ANSI_RED))
        for error_line in error_lines[:12]:
            lines.append("  " + error_line)


def _append_tool_results(lines: List[str], commands: List[dict]) -> None:
    for command in commands:
        tool = _format_command_label(command.get("command") or [])
        lines.append(f"  - {tool}: {_status_ok(command.get('ok', False))}")


def _append_tb_summary(lines: List[str], report: dict) -> None:
    summaries = list(report.get("tb_summary_lines") or [])
    if not summaries and report.get("sim_tail"):
        summaries = _extract_tb_summary_lines(report["sim_tail"])
    if not summaries:
        return
    lines.append("")
    for summary in summaries:
        lines.append(summary)


def _render_dv_compile_text(report: dict) -> str:
    lines = [
        _paint("FROG DV compile", _ANSI_BOLD),
        _paint("-" * 48, _ANSI_DIM),
    ]
    _append_static_summary(lines, report.get("checks") or [])
    lines.append("")
    lines.append(f"simulator: {report['simulator']}")
    if report.get("commands"):
        _append_tool_results(lines, report["commands"])
    if report["reason"]:
        lines.append("reason: " + report["reason"])
    _append_error_summary(lines, report)
    _append_log_links(lines, report)
    lines.append("")
    lines.append(_result_line(report["ok"]))
    return _human_output("FROG DV compile", report, "\n".join(lines))


def _render_config_qa_text(report: dict) -> str:
    lines = ["FROG config QA"]
    for check in report["checks"]:
        lines.append(f"  - {check['path']}: {_status_ok(check['ok'])}")
        if check["missing"]:
            lines.append("    missing markers: " + ", ".join(check["missing"]))
    lines.append(_result_line(report["ok"]))
    return _human_output("FROG config QA", report, "\n".join(lines))


def _render_sim_smoke_text(title: str, report: dict) -> str:
    lines = [
        _paint(title, _ANSI_BOLD),
        _paint("-" * 48, _ANSI_DIM),
    ]
    _append_static_summary(lines, report.get("checks") or [])
    lines.append("")
    lines.append("simulator: " + str(report.get("simulator", "not-run")))
    if report.get("commands"):
        _append_tool_results(lines, report["commands"])
    if report.get("reason"):
        lines.append(
            "reason: " + _normalize_diagnostic_text(report["reason"])
        )
    _append_tb_summary(lines, report)
    _append_error_summary(lines, report)
    _append_log_links(lines, report)
    lines.append("")
    result = report.get("result")
    if result in ("planned", "not-run"):
        lines.append("RESULT: " + str(result))
    else:
        lines.append(_result_line(bool(report.get("ok"))))
    return _human_output(title, report, "\n".join(lines))


def _render_rv32i_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG RV32I directed smoke", report)


def _render_mmio_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG MMIO directed smoke", report)


def _render_csr_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG CSR/trap directed smoke", report)


def _render_regfile_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG register-file directed smoke", report)


def _render_ps2_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG PS/2 directed smoke", report)


def _render_vga_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG VGA directed smoke", report)


def _render_uart_host_smoke_text(report: dict) -> str:
    return _render_sim_smoke_text("FROG UART host/control directed smoke", report)


def _render_regression_text(report: dict) -> str:
    level = report["level"]
    lines = [
        _paint(f"FROG platform regression ({level})", _ANSI_BOLD),
        _paint("-" * 48, _ANSI_DIM),
    ]
    if report.get("error"):
        lines.append(_paint("error:", _ANSI_BOLD, _ANSI_RED) + " " + report["error"])

    tests = report.get("tests") or []
    counts = report.get("counts") or {}
    passed = counts.get("passed", sum(
        1 for test in tests
        if str(test.get("result", "")).upper() == "PASS"
    ))
    total = counts.get("selected", len(tests) + len(
        report.get("not_run_labels") or []
    ))
    if tests:
        if report.get("dry_run"):
            planned = sum(1 for test in tests if test.get("result") == "planned")
            lines.append(
                f"tests: {total} selected; 0 executed; {planned} PLANNED"
            )
        elif counts:
            lines.append(
                f"tests: selected={total} PASS={counts['passed']} "
                f"FAIL={counts['failed']} PLANNED={counts['planned']} "
                f"NOT_RUN={counts['not_run']} "
                f"VALIDATED={counts['validated']}"
            )
        else:
            lines.append(
                f"tests: {passed}/{total} "
                f"{_status_ok(passed == total and report.get('ok', False))}"
            )
        if counts:
            lines.append(
                f"evidence: executed={counts['executed']} validated={counts['validated']} "
                f"passed={counts['passed']} failed={counts['failed']}"
            )
        lines.append("")

    for test in tests:
        raw_result = str(test.get("result") or "").lower().replace("-", "_")
        if raw_result in ("validated", "contract_pass"):
            status = _paint_human_state("NOT_RUN") + " (contract validated)"
        else:
            status = _paint_human_state(_human_state(
                test.get("result"), ok=test.get("ok"),
                dry_run=bool(report.get("dry_run")),
            ))
        lines.append(f"  {test['label']:<28} {status}")
        if raw_result in ("planned", "not_run", "validated", "contract_pass"):
            continue
        if test.get("ok"):
            continue
        # Failure details only — keep the pass list scannable.
        if test.get("timeout"):
            lines.append(
                f"    reason: timed out after {test.get('timeout_seconds')}s"
            )
        elif test.get("returncode") not in (0, None) and test.get("returncode") != 0:
            lines.append(f"    reason: exit code {test.get('returncode')}")
        if test.get("missing_log_markers"):
            lines.append(
                "    missing markers: "
                + ", ".join(test["missing_log_markers"])
            )
        if test.get("failure_summary"):
            for summary_line in test["failure_summary"]:
                lines.append("    " + summary_line)
        diagnostic = test.get("diagnostic") or {}
        if diagnostic:
            seed_text = (
                "not configured"
                if diagnostic.get("seed") is None
                else str(diagnostic["seed"])
            )
            lines.append(f"    selector: {diagnostic['selector']}")
            if diagnostic.get("software_image"):
                lines.append(
                    f"    software image: {diagnostic['software_image']}"
                )
            lines.append(
                "    seed/config: "
                f"{seed_text} / {diagnostic['config']}"
            )
            lines.append(f"    command: {diagnostic['command_text']}")
            lines.append(f"    log: {diagnostic['log']}")
            lines.append(
                f"    next debug surface: {diagnostic['next_debug_surface']}"
            )
        elif test.get("log"):
            lines.append(f"    log: {test['log']}")


    for label in report.get("not_run_labels") or []:
        lines.append(
            f"  {label:<28} {_paint_human_state('NOT_RUN')} (fail-fast)"
        )
    if report.get("dry_run") and report.get("ok"):
        lines.append("")
        lines.append("dry-run: commands validated; no tests run and no logs written")
    _append_log_links(lines, report)
    if _is_current_output_path(report, report.get("summary_json")):
        lines.append(f"Summary JSON: {report['summary_json']}")
    if _is_current_output_path(report, report.get("summary_markdown")):
        lines.append(f"Summary Markdown: {report['summary_markdown']}")
    lines.append("")
    result = report.get("result")
    if result == "planned":
        lines.append("RESULT: planned")
    else:
        lines.append(_result_line(bool(report.get("ok"))))
    return _human_output("FROG platform regression", report, "\n".join(lines))


def _render_stats_text(report: dict) -> str:
    lines = ["FROG CI statistics"]
    for item in report.get("reports", []):
        lines.append(
            f"  - {item['label']}: {item['status']} "
            f"[category={item['category']}, runner={item['runner']}, mode={item['mode']}]"
        )
        lines.append(f"    report: {item['report_path']}")
        if not item["ok"]:
            lines.append(f"    diagnostic: {item['diagnostic']}")
            lines.append(f"    triage: {item['failure_triage']}")
    summary = report.get("summary", {})
    if summary:
        lines.append(
            "summary: "
            f"reports={summary['reports_total']} pass={summary['reports_passed']} "
            f"fail={summary['reports_failed']} missing={summary['reports_missing']} "
            f"planned={summary['reports_planned']} skipped={summary['reports_skipped']} "
            f"tests={summary['tests_total']}"
        )
    if report.get("written"):
        lines.append("written:")
        lines.extend(f"  - {path}" for path in report["written"])
    elif report.get("dry_run"):
        lines.append("dry-run: report contract validated; no files written")
    lines.append(_result_line(bool(report.get("ok"))))
    return _human_output("FROG CI statistics", report, "\n".join(lines))


def _render_rtl_compile_text(report: dict) -> str:
    lines = [
        _paint("FROG RTL compile", _ANSI_BOLD),
        _paint("-" * 48, _ANSI_DIM),
    ]
    _append_static_summary(lines, report.get("checks") or [])
    structure = report.get("structure_check")
    if structure:
        summary = structure["summary"]
        lines.append(
            "structure check: " + _status_ok(structure["ok"]) +
            f" (files={summary['files']} modules={summary['modules']} "
            f"arrays={summary['arrays']} diagnostics={summary['diagnostics']})"
        )

    sim = report["simulator_compile"]
    lines.append("")
    lines.append(f"simulator compile: {sim['status']}")
    if sim.get("reason"):
        lines.append("  reason: " + sim["reason"])
    if sim.get("commands"):
        _append_tool_results(lines, sim["commands"])
    _append_error_summary(lines, sim)
    _append_log_links(lines, sim)
    lines.append("")
    lines.append(_result_line(report["ok"]))
    return _human_output(
        "FROG RTL compile", report, "\n".join(lines), details_payload=sim,
    )


def _render_check_list(lines: List[str], checks: List[dict]) -> None:
    for check in checks:
        lines.append(f"  - {check['path']}: {_status_ok(check['ok'])}")
        if check.get("missing"):
            lines.append("    missing markers: " + ", ".join(check["missing"]))


def _render_software_image_text(report: dict) -> str:
    if not report.get("ok", False) and "error" in report:
        return _human_output("FROG software image", report, "\n".join([
            f"FROG software image ({report['selector']})",
            _result_line(False),
            report["error"],
            "supported selectors: " + ", ".join(report["supported_selectors"]),
        ]))

    lines = [f"FROG software image ({report['selector']})"]
    _render_check_list(lines, report["checks"])
    lines.append("compiler: " + report["compiler"])
    lines.append("reason: " + report["reason"])
    for command in report.get("commands", []):
        if not command.get("ok", False):
            command_text = " ".join(command.get("command", []))
            lines.append(
                "failed command: " + command_text
                if command_text
                else "optional tool diagnostic:"
            )
            for output_line in command.get("output", "").strip().splitlines()[-12:]:
                lines.append("  " + output_line)
    if report["dry_run"]:
        lines.append("dry-run: no files written")
    elif report["written"]:
        lines.append("written:")
        for path in report["written"]:
            lines.append(f"  - {path}")
    lines.append(_result_line(report["ok"]))
    return _human_output("FROG software image", report, "\n".join(lines))


def _render_software_image_sim_text(report: dict) -> str:
    if not report.get("ok", False) and "error" in report:
        return _human_output("FROG software image simulation", report, "\n".join([
            f"FROG software image simulation ({report['selector']})",
            _result_line(False),
            report["error"],
            "supported selectors: " + ", ".join(report["supported_selectors"]),
        ]))

    lines = [f"FROG software image simulation ({report['selector']})"]
    lines.append("software_image: " + _status_ok(report["software_image"]["ok"]))
    _render_check_list(lines, report["checks"])
    lines.append("simulator: " + report["simulator"])
    if report.get("commands"):
        _append_tool_results(lines, report["commands"])
    lines.append("reason: " + report["reason"])
    _append_tb_summary(lines, report)
    _append_error_summary(lines, report)
    if report["dry_run"]:
        lines.append("dry-run: no files written")
    elif report["written"]:
        lines.append("written:")
        for path in report["written"]:
            lines.append(f"  - {path}")
    _append_log_links(lines, report)
    if report.get("result") == "planned":
        lines.append("RESULT: planned")
    elif report.get("result") == "contract-pass":
        lines.append("RESULT: contract-pass")
    else:
        lines.append(_result_line(report["ok"]))
    return _human_output("FROG software image simulation", report, "\n".join(lines))


def _render_quartus_text(report: dict) -> str:
    lines = [
        f"FROG {report.get('target', 'Quartus flow')} ({report.get('selector', 'unknown')})"
    ]
    if report.get("base_selector"):
        lines.append("fitted base selector: " + report["base_selector"])
    if report.get("project_dir"):
        lines.append("generated project: " + report["project_dir"])
    if report.get("tool"):
        lines.append("tool: " + report["tool"])
    if report.get("command"):
        lines.append("command: " + " ".join(report["command"]))
    lines.append("reason: " + report.get("reason", "unknown"))
    if report.get("artifacts"):
        lines.append("artifacts:")
        for name, artifact in report["artifacts"].items():
            state = "present" if artifact.get("present") else "missing/planned"
            lines.append(f"  - {name}: {artifact.get('path')} ({state})")
    if report.get("dry_run"):
        lines.append("dry-run: no project, reports, logs, MIFs, or Quartus outputs written")
    elif report.get("written"):
        lines.append("written:")
        lines.extend(f"  - {path}" for path in report["written"])
    if not report.get("ok") and report.get("output_tail"):
        lines.append("Quartus output tail:")
        lines.extend(f"  {line}" for line in report["output_tail"].splitlines())
    if report.get("status") == "planned":
        lines.append("RESULT: planned")
    else:
        lines.append(_result_line(report.get("ok", False)))
    return _human_output(
        "FROG Quartus flow", report, "\n".join(lines), include_technical=False
    )


def _render_safe_program_text(report: dict) -> str:
    lines = [f"FROG safe FPGA programming ({report.get('selector', 'unknown')})"]
    if report.get("base_selector"):
        lines.append("fitted base selector: " + report["base_selector"])
    if report.get("board"):
        lines.append(
            "identity: "
            f"{report.get('board')} / {report.get('project')} / {report.get('top')}"
        )
    if report.get("artifact_flow"):
        lines.append("artifact flow: " + report["artifact_flow"])
    sof = report.get("sof", {})
    if sof.get("path"):
        lines.append("SOF: " + sof["path"])
        lines.append(
            "SOF SHA-256: "
            + (
                str(sof.get("sha256"))
                if sof.get("sha256")
                else "not checked (dry-run)"
            )
        )
    tool = report.get("quartus_pgm", {})
    if tool.get("resolved") or tool.get("requested"):
        lines.append(
            "quartus_pgm: " + str(tool.get("resolved") or tool.get("requested"))
        )
    cable = report.get("cable", {})
    if cable.get("selected"):
        lines.append(f"USB-Blaster: {cable['selected']} (index {cable.get('index')})")
    programming = report.get("programming", {})
    if programming.get("attempted"):
        lines.append("JTAG programming: " + ("success" if report.get("ok") else "failed"))
    lines.append("reason: " + report.get("reason", "unknown"))
    if report.get("remediation") and report.get("remediation") != "none":
        lines.append("remediation: " + report["remediation"])
    failures = report.get("verification", {}).get("failures", [])
    if failures:
        lines.append("verification failures:")
        lines.extend(f"  - {item}" for item in failures)
    if report.get("dry_run"):
        lines.append("dry-run: no tools, hardware, or generated output touched")
    elif report.get("written"):
        lines.append("written:")
        lines.extend(f"  - {path}" for path in report["written"])
    lines.append("RESULT: planned" if report.get("status") == "planned" else _result_line(report.get("ok", False)))
    return _human_output(
        "FROG safe FPGA programming", report, "\n".join(lines)
    )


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
        return _human_output("FROG builder bootstrap", report, "\n".join(lines))

    for step in report["steps"]:
        lines.append(f"{step['name']}: {_status_ok(step['ok'])}")
        if step["name"] == "config_qa":
            lines.append(_render_config_qa_text(step["report"]))
    lines.append("")
    lines.append("Implemented targets:")
    for target in report["targets"]:
        if target["status"] == "implemented":
            lines.append(f"  - {target['name']} [{target['runner']}]")
    lines.append("")
    lines.append(_result_line(report["ok"]))
    return _human_output("FROG builder bootstrap", report, "\n".join(lines))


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


def _friendly_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="frog-build",
        description=(
            "Run friendly FROG simulation, regression, lint, software-image, "
            "FPGA, and statistics commands through builder-owned actions."
        ),
        epilog=(
            "FPGA flows:\n"
            "  full          Build a new SOF; does not program the board.\n"
            "  reload        Update software MIFs and assemble a new SOF; does not program.\n"
            "  program       Program an existing authenticated SOF over JTAG; does not compile.\n"
            "Aliases: full-compile, mif-reload, and safe-program.\n"
            "Use -selector for clarity in FPGA commands; the older -test spelling remains supported.\n"
            "Friendly -dry_run prints only the resolved builder command."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("-ip", "--ip", required=True,
                        help="IP selector; frog_cpu and rv_cpu are supported.")
    parser.add_argument(
        "-test", "--test", "-selector", "--selector", dest="test",
        help=(
            "Named simulation test, or registered software-image selector "
            "when used with -fpga/-software_image. -selector is the clearer "
            "FPGA spelling; -test remains backward-compatible."
        ),
    )
    parser.add_argument("-regress", "--regress",
                        choices=rv32i_conformance.LEVELS,
                        help="Run a platform regression level.")
    parser.add_argument("-label", "--label",
                        help="Select one stable label from a regression level.")
    parser.add_argument("-lint", "--lint", nargs="?", const="rtl",
                        choices=("rtl", "dv"),
                        help="Run RTL lint/static checks (default) or DV checks.")
    parser.add_argument("-fpga", "--fpga", choices=tuple(FRIENDLY_FPGA_ACTIONS),
                        help=(
                            "Select FPGA synth, full, reload, or program; "
                            "descriptive aliases are also accepted."
                        ))
    parser.add_argument(
        "-software_image", "--software-image", action="store_true",
        help=(
            "Build only the selected software image and MIFs; does not run "
            "Quartus, create a SOF, or touch hardware."
        ),
    )
    parser.add_argument(
        "-software_toolchain", "--software-toolchain",
        choices=software_image.TOOLCHAIN_BACKENDS,
        help=(
            "Build software with native tools or the default WSL distribution "
            "for software-image, FPGA synth/full/reload, or regression flows."
        ),
    )
    parser.add_argument(
        "-artifact_flow", "--artifact-flow", choices=fpga_program.ARTIFACT_FLOWS,
        help="For -fpga program only, choose auto, full, or reload SOF evidence.",
    )
    parser.add_argument(
        "-base_selector", "--base-selector",
        help=(
            "For FPGA reload/program, use this registered selector's full "
            "compile as the fitted-design base."
        ),
    )
    parser.add_argument(
        "-quartus_pgm", "--quartus-pgm",
        help="For -fpga program only, select the quartus_pgm executable.",
    )
    parser.add_argument(
        "-cable", "--cable",
        help="For -fpga program only, select an exact USB-Blaster name or index.",
    )
    parser.add_argument("-stats", "--stats", action="store_true",
                        help="Collect builder-owned project/CI statistics.")
    parser.add_argument("-dry_run", "--dry-run", action="store_true",
                        dest="dry_run",
                        help="Print the resolved Python command without running it.")
    parser.add_argument("-json", "--json", action="store_true", dest="as_json",
                        help="Emit JSON for command resolution or the selected action.")
    return parser


def _resolve_friendly_command(args: argparse.Namespace) -> List[str]:
    if args.ip not in ("frog_cpu", "rv_cpu"):
        raise ValueError(
            f"unsupported IP '{args.ip}'; supported IPs: frog_cpu, rv_cpu"
        )

    selected_modes = sum((
        bool(args.regress), args.lint is not None, bool(args.fpga),
        args.software_image, args.stats,
        bool(args.test and not args.fpga and not args.software_image),
    ))
    if selected_modes != 1:
        raise ValueError(
            "select exactly one of -test, -regress, -lint, -software_image, "
            "-fpga, or -stats"
        )
    if args.label and not args.regress:
        raise ValueError("-label requires -regress")
    if args.software_toolchain and not (
        args.fpga or args.regress or args.software_image
    ):
        raise ValueError(
            "-software_toolchain requires -software_image, -fpga, or -regress"
        )
    fpga_action = FRIENDLY_FPGA_ACTIONS.get(args.fpga)
    if fpga_action == "-safe_program" and args.software_toolchain:
        raise ValueError("-software_toolchain is not used by -fpga program")
    if args.base_selector and fpga_action not in {"-mif_reload", "-safe_program"}:
        raise ValueError("-base_selector requires -fpga reload or -fpga program")
    if args.base_selector and args.base_selector not in SOFTWARE_IMAGE_SELECTORS:
        supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
        raise ValueError(
            f"unsupported FPGA base image '{args.base_selector}'; "
            f"supported images: {supported}"
        )
    program_options = {
        "-artifact_flow": args.artifact_flow,
        "-quartus_pgm": args.quartus_pgm,
        "-cable": args.cable,
    }
    if any(program_options.values()) and fpga_action != "-safe_program":
        used = next(flag for flag, value in program_options.items() if value)
        raise ValueError(f"{used} requires -fpga program")

    if args.fpga:
        if not args.test:
            raise ValueError(f"-fpga {args.fpga} requires -test <image-selector>")
        if args.test not in SOFTWARE_IMAGE_SELECTORS:
            supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
            raise ValueError(
                f"unsupported FPGA image '{args.test}'; "
                f"supported images: {supported}"
            )
        command = [fpga_action, "-selector", args.test]
        if args.software_toolchain:
            command.extend(("-software_toolchain", args.software_toolchain))
        if args.base_selector:
            command.extend(("-base_selector", args.base_selector))
        for flag, value in program_options.items():
            if value:
                command.extend((flag, value))
    elif args.software_image:
        if not args.test:
            raise ValueError("-software_image requires -selector <image-selector>")
        if args.test not in SOFTWARE_IMAGE_SELECTORS:
            supported = ", ".join(sorted(SOFTWARE_IMAGE_SELECTORS))
            raise ValueError(
                f"unsupported software image '{args.test}'; "
                f"supported images: {supported}"
            )
        command = ["-software_image", "-selector", args.test]
        if args.software_toolchain:
            command.extend(("-software_toolchain", args.software_toolchain))
    elif args.regress:
        if args.label:
            manifest = _load_regression_manifest()
            tests = _regression_tests_for_level(manifest, args.regress)
            supported_labels = {test["label"] for test in tests}
            if args.label not in supported_labels:
                supported = ", ".join(sorted(supported_labels))
                raise ValueError(
                    f"unsupported label '{args.label}' for {args.regress}; "
                    f"supported labels: {supported}"
                )
        command = ["-regression", "-level", args.regress]
        if args.label:
            command.extend(("-label", args.label))
        if args.software_toolchain:
            command.extend(("-software_toolchain", args.software_toolchain))
    elif args.lint:
        command = ["-rtl_compile" if args.lint == "rtl" else "-dv_compile"]
    elif args.stats:
        command = ["-stats_collection"]
    else:
        try:
            command = list(FRIENDLY_TEST_ACTIONS[args.test])
        except KeyError as exc:
            supported = ", ".join(sorted(FRIENDLY_TEST_ACTIONS))
            raise ValueError(
                f"unsupported test '{args.test}'; supported tests: {supported}"
            ) from exc

    if args.as_json:
        command.append("-json")
    return command


def _friendly_command_text(command: List[str]) -> str:
    return "python tools/build/frog_builder.py " + " ".join(command)


def _run_friendly(argv: List[str]) -> int:
    args = _friendly_parser().parse_args(argv)
    try:
        command = _resolve_friendly_command(args)
    except ValueError as exc:
        sys.stderr.write(f"frog-build: {exc}\n")
        return 2

    if args.dry_run:
        rendered = _friendly_command_text(command)
        report = {
            "target": "friendly_command",
            "ok": True,
            "dry_run": True,
            "resolved_argv": command,
            "command": rendered,
        }
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_human_output(
                "FROG command resolution", report,
                "resolved command: " + rendered,
            ))
        return 0
    return main(command)


def _usage() -> str:
    return (
        "usage: frog-build <action> [flags]\n"
        "\n"
        "implemented actions:\n"
        "  -bootstrap       run hosted-safe builder bootstrap target\n"
        "  -host_check      run host dependency report\n"
        "  -config_qa       validate builder-owned config and generated contracts\n"
        "  -memory_map_check validate canonical YAML and generated consumers\n"
        "  -memory_map_generate regenerate declared RTL/C/linker consumers\n"
        "  -rtl_compile     run bootstrap RTL package/macro static checks\n"
        "  -dv_compile      validate CPU/UART/PS2 TBs; add -simulator to compile\n"
        "  -rv32i_smoke     run directed RV32I arith/branch/jump/load-store smoke\n"
        "  -rv32i_conformance validate/run focused RV32I programs with -level level0|level1|level2|all\n"
        "  -mmio_smoke      run directed MMIO register smoke with ModelSim/Questa\n"
        "  -csr_smoke       run directed machine CSR, illegal-trap, and mret smoke\n"
        "  -regfile_smoke   run directed register-file structural smoke\n"
        "  -ps2_smoke       run PS/2 frame, FIFO, MMIO, and error smoke\n"
        "  -vga_smoke       run VGA text/font memory, pixel, and timing smoke\n"
        "  -uart_host_smoke run directed UART host/control packet smoke with ModelSim/Questa\n"
        "  -regression      run manifest-selected platform tests with -level level0|level1|level2\n"
        "  -software_image  validate/build a software image selector\n"
        "                   (creates software/MIF artifacts only; no SOF or hardware)\n"
        "  -software_image_sim build and run a software selector through SoC RTL\n"
        "                      (-prebuilt verifies an existing generated image)\n"
        "  -quartus_synth   materialize and run Quartus analysis/synthesis\n"
        "  -quartus_full_compile build a new SOF; does not program the board\n"
        "  -mif_reload      update MIFs and assemble a new SOF; does not program\n"
        "  -safe_program    program an existing authenticated SOF over JTAG; no compile\n"
        "  -stats_collection collect builder JSON reports into CI statistics\n"
        "  -wiki_generation generate the static wiki site\n"
        "  -list_targets    list implemented and planned builder targets\n"
        "\n"
        "common flags: -tag <tag>, -json, -dry_run, -simulator, -label <test-label>\n"
        "FPGA/software flag: -software_toolchain native|wsl\n"
        "\n"
        "friendly forms:\n"
        "  -ip frog_cpu -test <name>        run a named simulation/test action\n"
        "  -ip frog_cpu -regress <level>    run level0, level1, or level2 regression\n"
        "  -ip frog_cpu -lint [rtl|dv]       run static/compile checks\n"
        "  -ip frog_cpu -software_image -selector <image>\n"
        "                                      build software/MIF artifacts only\n"
        "  -ip frog_cpu -fpga <flow> -selector <image>\n"
        "                                      select synth/full/reload/program\n"
        "                                      (-test remains an alias for -selector)\n"
        "  -ip frog_cpu -stats              collect builder-owned statistics\n"
        "  add -dry_run to print the resolved Python command without execution\n"
    )


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _CURRENT_REPORT_OUTPUTS.clear()
    if not argv or argv[0] in ("-h", "--help"):
        stream = sys.stdout if argv and argv[0] in ("-h", "--help") else sys.stderr
        stream.write(_usage())
        return 0 if argv else 2

    if argv[0] in ("-ip", "--ip"):
        return _run_friendly(argv)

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

    if action in (
        "-memory_map_check",
        "--memory-map-check",
        "-memory_map_generate",
        "--memory-map-generate",
    ):
        allowed = {"-json", "--json"}
        unknown = [item for item in rest if item not in allowed]
        if unknown:
            sys.stderr.write(
                f"frog-build: unrecognized arguments for {action}: {' '.join(unknown)}\n"
            )
            return 2
        as_json = "-json" in rest or "--json" in rest
        report = run_memory_map(
            generate=action in ("-memory_map_generate", "--memory-map-generate")
        )
        if as_json:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            detail_lines = [f"ACTION: memory-map-{report.get('action')}"]
            for item in report.get("diagnostics", []):
                detail_lines.append(f"ERROR: {item.get('message')}")
                detail_lines.append(f"YAML KEY: {item.get('yaml_key')}")
                detail_lines.append(f"REMEDIATION: {item.get('remediation')}")
            print(_human_output(
                "FROG memory map", report, "\n".join(detail_lines)
            ))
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
            _safe_print(_render_rtl_compile_text(report))
        return 0 if report["ok"] else 1

    if action in ("-rv32i_smoke", "--rv32i-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_rv32i_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_rv32i_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-rv32i_conformance", "--rv32i-conformance"):
        try:
            args = _rv32i_conformance_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_rv32i_conformance(
            level=args.level,
            test_id=args.test_id,
            dry_run=args.dry_run,
            toolchain_backend=args.software_toolchain,
        )
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_rv32i_conformance_text(report))
        return 0 if report["ok"] else 1

    if action in ("-mmio_smoke", "--mmio-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_mmio_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_mmio_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-csr_smoke", "--csr-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_csr_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_csr_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-regfile_smoke", "--regfile-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_regfile_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_regfile_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-ps2_smoke", "--ps2-smoke"):
        if any(flag in rest for flag in ("-h", "--help")):
            sys.stdout.write(_usage())
            return 0
        allowed_flags = {"-json", "--json", "-dry_run", "--dry-run"}
        unknown_flags = [flag for flag in rest if flag not in allowed_flags]
        if unknown_flags:
            sys.stderr.write(
                f"frog-build: unrecognized arguments for {action}: "
                f"{' '.join(unknown_flags)}\n"
            )
            return 2
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_ps2_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_ps2_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-vga_smoke", "--vga-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_vga_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_vga_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-uart_host_smoke", "--uart-host-smoke",
                  "-uart_debug_smoke", "--uart-debug-smoke"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        report = run_uart_host_smoke(dry_run=dry_run)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_uart_host_smoke_text(report))
        return 0 if report["ok"] else 1

    if action in ("-dv_compile", "--dv-compile"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        run_simulator = "-simulator" in rest or "--simulator" in rest
        report = run_dv_compile(dry_run=dry_run, run_simulator=run_simulator)
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_dv_compile_text(report))
        return 0 if report["ok"] else 1

    if action in ("-regression", "--regression"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        level = _value_after_flag(rest, "-level", "--level")
        label = _value_after_flag(rest, "-label", "--label")
        toolchain_backend = _value_after_flag(rest, "-software_toolchain", "--software-toolchain") or "native"
        if level is None:
            sys.stderr.write(
                "frog-build regression: -level is required; supported levels: level0, level1, level2\n"
            )
            return 2
        if toolchain_backend not in software_image.TOOLCHAIN_BACKENDS:
            sys.stderr.write(
                "frog-build regression: unsupported software toolchain backend "
                f"'{toolchain_backend}'; supported: "
                + ", ".join(software_image.TOOLCHAIN_BACKENDS)
                + "\n"
            )
            return 2
        report = run_regression(
            level=level, label=label, dry_run=dry_run,
            toolchain_backend=toolchain_backend,
        )
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_regression_text(report))
        return 0 if report["ok"] else 1

    if action in ("-software_image", "--software-image"):
        try:
            args = _software_image_action_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_software_image(
            selector=args.selector,
            dry_run=args.dry_run,
            toolchain_backend=args.software_toolchain,
        )
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_render_software_image_text(report))
        return 0 if report["ok"] else 1

    if action in ("-software_image_sim", "--software-image-sim"):
        as_json = "-json" in rest or "--json" in rest
        toolchain_backend = _value_after_flag(rest, "-software_toolchain", "--software-toolchain") or "native"
        if toolchain_backend not in software_image.TOOLCHAIN_BACKENDS:
            sys.stderr.write(
                "frog-build software_image_sim: unsupported software toolchain backend "
                f"'{toolchain_backend}'; supported: "
                + ", ".join(software_image.TOOLCHAIN_BACKENDS)
                + "\n"
            )
            return 2
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        prebuilt = "-prebuilt" in rest or "--prebuilt" in rest
        selector = _value_after_flag(rest, "-selector", "--selector") or "c-smoke"
        report = run_software_image_sim(
            selector=selector, dry_run=dry_run, prebuilt=prebuilt,
            toolchain_backend=toolchain_backend,
        )
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            print(_render_software_image_sim_text(report))
        return 0 if report["ok"] else 1

    if action in ("-quartus_synth", "--quartus-synth"):
        try:
            args = _quartus_action_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_quartus_synth(
            selector=args.selector,
            dry_run=args.dry_run,
            software_toolchain=args.software_toolchain,
        )
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_quartus_text(report))
        return 0 if report["ok"] else 1

    if action in ("-quartus_full_compile", "--quartus-full-compile"):
        try:
            args = _quartus_action_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_quartus_full_compile(
            selector=args.selector,
            dry_run=args.dry_run,
            software_toolchain=args.software_toolchain,
        )
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_quartus_text(report))
        return 0 if report["ok"] else 1

    if action in ("-mif_reload", "--mif-reload"):
        try:
            args = _quartus_action_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_mif_reload(
            selector=args.selector,
            dry_run=args.dry_run,
            software_toolchain=args.software_toolchain,
            base_selector=args.base_selector,
        )
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            _safe_print(_render_quartus_text(report))
        return 0 if report["ok"] else 1

    if action in ("-safe_program", "--safe-program"):
        try:
            args = _safe_program_action_parser(action).parse_args(rest)
        except SystemExit as exc:
            return int(exc.code)
        report = run_safe_program(
            selector=args.selector,
            dry_run=args.dry_run,
            artifact_flow=args.artifact_flow,
            quartus_pgm_path=args.quartus_pgm,
            cable=args.cable,
            base_selector=args.base_selector,
        )
        if args.as_json:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            _safe_print(_render_safe_program_text(report))
        return 0 if report["ok"] else 1

    if action in ("-stats_collection", "--stats-collection"):
        as_json = "-json" in rest or "--json" in rest
        dry_run = "-dry_run" in rest or "--dry-run" in rest
        config_value = _value_after_flag(rest, "-config", "--config")
        output_value = _value_after_flag(rest, "-output", "--output")
        config_path = REPO_ROOT / (config_value or "cfg/ci/stats_collection.json")
        output_path = Path(output_value) if output_value else None
        try:
            report = ci_stats.collect(
                REPO_ROOT, config_path, output_override=output_path, dry_run=dry_run
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            report = {
                "target": "stats_collection", "ok": False,
                "dry_run": dry_run, "reports": [], "written": [],
                "error": str(exc),
            }
        if as_json:
            print(json.dumps(report, indent=2))
        else:
            if report.get("error"):
                print(_human_output(
                    "FROG CI statistics", report,
                    "FROG CI statistics\nerror: " + report["error"],
                ))
            else:
                print(_render_stats_text(report))
        return 0 if report["ok"] else 1

    if action in ("-wiki_generation", "--wiki-generation"):
        # Keep bootstrap/config actions standard-library-only. The optional
        # pinned Markdown dependency is loaded only for wiki generation.
        from tools.wiki_creator import wiki_creator
        return wiki_creator.main(rest)

    if action in ("-list_targets", "--list-targets"):
        return _print_targets("-json" in rest or "--json" in rest)

    sys.stderr.write(f"frog-build: action '{action}' is not implemented.\n")
    sys.stderr.write("frog-build: run 'frog-build --help' for implemented actions.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
