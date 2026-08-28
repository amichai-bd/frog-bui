"""Fail-closed DE10-Lite programming through builder-declared SOF evidence."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from tools.build import process_runner, quartus_flow


PROGRAM_SCHEMA = "frog.fpga_program.v1"
ARTIFACT_FLOWS = ("auto", "full", "reload")
DISCOVERY_TIMEOUT_SECONDS = 30
PROGRAM_TIMEOUT_SECONDS = 120
MIN_SOF_BYTES = 1024

_CABLE_RE = re.compile(r"^\s*(\d+)\)\s+(.+?)\s*$")
_SUCCESS_BANNER_RE = re.compile(
    r"Quartus(?:\s+Prime)?\s+Programmer\s+was\s+successful", re.IGNORECASE
)
_SUCCESS_PROGRESS_RE = re.compile(r"\b100%\s*\(successful\)", re.IGNORECASE)
_SUCCESS_CONFIGURED_RE = re.compile(
    r"\bConfiguration\s+succeeded\s*--\s*[1-9]\d*\s+device\(s\)\s+configured\b",
    re.IGNORECASE,
)
_SUCCESS_OPERATIONS_RE = re.compile(
    r"\bSuccessfully\s+performed\s+operation\(s\)", re.IGNORECASE
)
_ERROR_RE = re.compile(
    r"(?:^|\n)\s*(?:Error(?:\s*\(|\s*:)|.*\b(?:failed|failure|unsuccessful)\b)",
    re.IGNORECASE,
)


class ProgrammingError(ValueError):
    """A programming contract or safety check failed."""


def _repo_relative(repo_root: Path, path: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def _sha256(path: Path) -> str:
    return quartus_flow._sha256(path)


def _safe_repo_path(repo_root: Path, value: str, label: str) -> Path:
    return quartus_flow._safe_relative_path(repo_root, value, label)


def _json_mapping(path: Path, label: str) -> dict:
    return quartus_flow._json_mapping(path, label)


def _has_link_or_reparse_ancestor(root: Path, path: Path) -> Optional[Path]:
    root = root.resolve()
    try:
        relative = path.relative_to(root)
    except ValueError:
        return path
    current = root
    if quartus_flow._link_or_reparse(current):
        return current
    for part in relative.parts:
        current = current / part
        if current.exists() and quartus_flow._link_or_reparse(current):
            return current
    return None


def _resolve_tool(
    repo_root: Path,
    requested: str,
    which: Callable[[str], Optional[str]],
) -> Tuple[Optional[str], str]:
    """Resolve an absolute, repo-relative, or PATH-provided quartus_pgm."""
    candidate = Path(requested)
    has_separator = any(separator in requested for separator in ("/", "\\"))
    if candidate.is_absolute() or has_separator:
        resolved = candidate if candidate.is_absolute() else repo_root / candidate
        resolved = resolved.resolve()
        if not resolved.is_file():
            return None, f"requested quartus_pgm path is missing: {resolved}"
        return str(resolved), (
            "absolute path" if candidate.is_absolute() else "repository-relative path"
        )
    found = which(requested)
    if not found:
        return None, (
            f"{requested} was not found on PATH; install Intel Quartus, fix PATH, "
            "or pass -quartus_pgm <absolute-or-repo-relative-path>"
        )
    resolved = Path(found).resolve()
    if not resolved.is_file():
        return None, f"PATH resolved quartus_pgm to a non-file: {resolved}"
    return str(resolved), "PATH"


def _program_root(repo_root: Path, selector: str, manifest: dict) -> Path:
    stable = quartus_flow._flow_root_for_attempt(
        repo_root, selector, quartus_flow.PROGRAM_FLOW
    )
    generated = _safe_repo_path(
        repo_root, manifest["generated_root"], "generated_root"
    )
    configured = (
        generated
        / selector
        / manifest["flows"][quartus_flow.PROGRAM_FLOW]["output_subdir"]
    )
    if configured.resolve() != stable:
        raise ProgrammingError(
            "safe_program output_subdir does not match the stable programming root"
        )
    return stable


def _program_lock_path(repo_root: Path, selector: str) -> Path:
    flow_root = quartus_flow._flow_root_for_attempt(
        repo_root, selector, quartus_flow.PROGRAM_FLOW
    )
    return flow_root.parent / ".safe_program.lock"


def _acquire_program_lock(repo_root: Path, selector: str) -> Path:
    lock_path = _program_lock_path(repo_root, selector)
    linked = _has_link_or_reparse_ancestor(repo_root.resolve(), lock_path.parent)
    if linked is not None:
        raise ProgrammingError(
            f"safe-program lock path contains a link/reparse entry: {linked}"
        )
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(
            lock_path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
    except FileExistsError as exc:
        raise ProgrammingError(
            "another safe_program attempt owns the selector lock; wait for it "
            "to finish, or remove a proven-stale generated lock"
        ) from exc
    try:
        os.write(descriptor, f"pid={os.getpid()}\n".encode("ascii"))
    finally:
        os.close(descriptor)
    return lock_path


def build_plan(
    repo_root: Path,
    selector: str,
    artifact_flow: str = "auto",
    quartus_pgm: Optional[str] = None,
    cable: Optional[str] = None,
    base_selector: Optional[str] = None,
) -> dict:
    if artifact_flow not in ARTIFACT_FLOWS:
        raise ProgrammingError(
            f"unsupported artifact flow '{artifact_flow}'; supported: "
            + ", ".join(ARTIFACT_FLOWS)
        )
    manifest_path = repo_root / quartus_flow.BOARD_MANIFEST
    manifest = quartus_flow.validate_board_manifest(
        repo_root, quartus_flow.load_board_manifest(manifest_path)
    )
    program_root = _program_root(repo_root, selector, manifest)
    full_plan = quartus_flow.build_plan(
        repo_root, selector, "quartus_full_compile"
    )
    reload_plan = quartus_flow.build_reload_plan(
        repo_root, selector, base_selector=base_selector
    )
    if artifact_flow == "auto":
        reload_present = any(
            path.exists()
            for path in (
                reload_plan["flow_root"],
                reload_plan["report_json"],
                reload_plan["materialization_manifest"],
            )
        )
        selected_flow = "mif_reload" if reload_present else "quartus_full_compile"
    else:
        selected_flow = {
            "full": "quartus_full_compile",
            "reload": "mif_reload",
        }[artifact_flow]
    if (
        selected_flow == "quartus_full_compile"
        and reload_plan["base_selector"] != selector
    ):
        reload_plan = quartus_flow.build_reload_plan(repo_root, selector)
    source_plan = reload_plan if selected_flow == "mif_reload" else full_plan
    sof_name = f"{manifest['project']}.sof"
    sof = source_plan["outputs"][sof_name]
    return {
        "manifest": manifest,
        "manifest_path": manifest_path,
        "selector": selector,
        "base_selector": reload_plan["base_selector"],
        "artifact_selection": artifact_flow,
        "artifact_flow": selected_flow,
        "source_plan": source_plan,
        "full_plan": full_plan,
        "reload_plan": reload_plan,
        "sof_name": sof_name,
        "sof": sof,
        "flow_root": program_root,
        "reports_dir": program_root / "reports",
        "report_json": program_root / "reports" / "safe_program.json",
        "report_markdown": program_root / "reports" / "safe_program.md",
        "log": program_root / "reports" / "safe_program.log",
        "snapshot": program_root / "authenticated" / sof_name,
        "lock": program_root.parent / ".safe_program.lock",
        "requested_tool": quartus_pgm or manifest["flows"][quartus_flow.PROGRAM_FLOW]["tool"],
        "requested_cable": cable,
    }


def _base_report(repo_root: Path, plan: dict, dry_run: bool) -> dict:
    manifest = plan["manifest"]
    source = plan["source_plan"]
    return {
        "schema": PROGRAM_SCHEMA,
        "target": quartus_flow.PROGRAM_FLOW,
        "selector": plan["selector"],
        "base_selector": plan["base_selector"],
        "board": manifest["board"],
        "device": manifest["device"],
        "project": manifest["project"],
        "top": manifest["top"],
        "runner": "self-hosted",
        "dry_run": dry_run,
        "ok": False,
        "status": "failed",
        "reason": "not run",
        "remediation": "",
        "artifact_selection": plan["artifact_selection"],
        "artifact_flow": plan["artifact_flow"],
        "artifact_report": _repo_relative(repo_root, source["report_json"]),
        "artifact_report_sha256": None,
        "materialization_manifest": _repo_relative(
            repo_root, source["materialization_manifest"]
        ),
        "materialization_manifest_sha256": None,
        "sof": {
            "path": _repo_relative(repo_root, plan["sof"]),
            "present": plan["sof"].is_file(),
            "size_bytes": plan["sof"].stat().st_size if plan["sof"].is_file() else 0,
            "sha256": None,
            "pre_program_sha256": None,
            "post_program_sha256": None,
        },
        "execution_lock": _repo_relative(repo_root, plan["lock"]),
        "program_snapshot": {
            "path": _repo_relative(repo_root, plan["snapshot"]),
            "present": False,
            "size_bytes": 0,
            "sha256": None,
            "pre_program_sha256": None,
            "post_program_sha256": None,
        },
        "quartus_pgm": {
            "requested": plan["requested_tool"],
            "resolved": None,
            "resolution": None,
        },
        "cable": {
            "requested": plan["requested_cable"],
            "selected": None,
            "index": None,
            "discovered": [],
        },
        "commands": {
            "discovery": [plan["requested_tool"], "-l"],
            "program": [
                plan["requested_tool"],
                "-c",
                plan["requested_cable"] or "<USB-Blaster index>",
                "-m",
                "JTAG",
                "-o",
                f"p;{plan['snapshot'].resolve()}",
            ],
        },
        "discovery": {
            "attempted": False,
            "returncode": None,
            "timed_out": False,
            "cleanup_ok": None,
            "output_tail": "",
        },
        "programming": {
            "attempted": False,
            "returncode": None,
            "timed_out": False,
            "cleanup_ok": None,
            "output_tail": "",
        },
        "verification": {
            "artifact_contract": False,
            "sof_path_is_builder_declared": False,
            "sof_hash_matches_contract": False,
            "program_snapshot_matches_authenticated_sof": False,
            "provenance_unchanged_before_programming": False,
            "source_sof_unchanged_during_programming": False,
            "program_snapshot_unchanged_during_programming": False,
            "usb_blaster_discovered": False,
            "quartus_success_banner": False,
            "progress_100_percent": False,
            "configuration_succeeded": False,
            "operations_succeeded": False,
            "configuration_success_evidence": False,
            "no_error_signature": False,
            "ok": False,
            "failures": [],
        },
        "uart_sanity": {
            "checked": False,
            "status": "not_run",
            "reason": "UART ping is a separate post-program hardware verdict.",
        },
        "invalidated_previous_output": False,
        "written": [],
    }


def _fail(report: dict, reason: str, remediation: str) -> dict:
    report.update(ok=False, status="failed", reason=reason, remediation=remediation)
    return report


def _validate_identity(mapping: dict, expected: dict, label: str, failures: List[str]) -> None:
    for key, value in expected.items():
        if mapping.get(key) != value:
            failures.append(f"{label} {key} must be {value!r}")


def _validate_current_image(
    repo_root: Path,
    selector: str,
    materialization: dict,
    image_validator: Callable[[str], dict],
    failures: List[str],
) -> None:
    image_report = image_validator(selector)
    if not image_report.get("ok"):
        failures.append(
            "selected software image is missing or stale: "
            + image_report.get("reason", "current-image validation failed")
        )
        return
    manifest_value = image_report.get("artifacts", {}).get("image_manifest")
    if not isinstance(manifest_value, str):
        failures.append("current software-image report has no image_manifest")
        return
    try:
        current_manifest_path = _safe_repo_path(
            repo_root, manifest_value, "current software-image manifest"
        )
        current_manifest = _json_mapping(
            current_manifest_path, "current software-image manifest"
        )
        current_manifest_sha256 = _sha256(current_manifest_path)
    except (OSError, quartus_flow.QuartusFlowError) as exc:
        failures.append(str(exc))
        return
    if materialization.get("software_image_manifest") != manifest_value:
        failures.append(
            "artifact materialization names a different software-image manifest"
        )
    if (
        materialization.get("software_image_manifest_sha256")
        != current_manifest_sha256
    ):
        failures.append("artifact software-image manifest hash is stale")
    if materialization.get("software_image") != current_manifest:
        failures.append(
            "artifact software-image provenance differs from the current selector image"
        )


def _validate_artifact(
    repo_root: Path,
    plan: dict,
    image_validator: Callable[[str], dict],
) -> dict:
    failures: List[str] = []
    source = plan["source_plan"]
    expected_sof = plan["sof"]
    generated_root = (repo_root.resolve() / quartus_flow.GENERATED_ROOT).resolve()
    expected_flow_root = source["flow_root"].resolve()
    try:
        expected_sof.resolve().relative_to(generated_root)
        expected_sof.resolve().relative_to(expected_flow_root)
    except ValueError:
        failures.append("selected SOF path escapes its builder-generated flow root")
    source_tree = (repo_root / "src").resolve()
    try:
        expected_sof.resolve().relative_to(source_tree)
    except ValueError:
        pass
    else:
        failures.append("source-tree/ad-hoc SOFs are prohibited")
    linked = _has_link_or_reparse_ancestor(expected_flow_root, expected_sof)
    if linked is not None:
        failures.append(f"selected SOF path contains a link/reparse entry: {linked}")

    try:
        try:
            initial_artifact_report_sha256 = _sha256(source["report_json"])
        except OSError as exc:
            raise quartus_flow.QuartusFlowError(
                f"selected artifact report is unavailable or invalid: {exc}"
            ) from exc
        try:
            initial_materialization_sha256 = _sha256(
                source["materialization_manifest"]
            )
        except OSError as exc:
            raise quartus_flow.QuartusFlowError(
                f"selected materialization manifest is unavailable or invalid: {exc}"
            ) from exc
        flow_report = _json_mapping(source["report_json"], "selected artifact report")
        materialization = _json_mapping(
            source["materialization_manifest"], "selected materialization manifest"
        )
    except quartus_flow.QuartusFlowError as exc:
        failures.append(str(exc))
        return {
            "ok": False,
            "failures": failures,
            "sof_sha256": None,
            "flow_report": {},
            "materialization": {},
        }

    expected_identity = {
        "schema": quartus_flow.FLOW_SCHEMA,
        "target": plan["artifact_flow"],
        "flow": plan["artifact_flow"],
        "selector": plan["selector"],
        "project": plan["manifest"]["project"],
        "status": "success",
        "ok": True,
    }
    if plan["artifact_flow"] == "mif_reload":
        expected_identity["base_selector"] = plan["base_selector"]
    _validate_identity(flow_report, expected_identity, "artifact report", failures)
    if flow_report.get("returncode") != 0 or flow_report.get("timed_out"):
        failures.append("artifact report does not record a clean Quartus exit")
    software_summary = flow_report.get("software_image")
    if not isinstance(software_summary, dict):
        failures.append("artifact report software_image must be a mapping")
    else:
        if software_summary.get("selector") != plan["selector"]:
            failures.append("artifact report software selector does not match request")
        if software_summary.get("ok") is not True:
            failures.append("artifact report lacks a successful software image")

    if plan["artifact_flow"] == "quartus_full_compile":
        compatibility, authenticated_materialization = (
            quartus_flow._base_compile_compatibility(
                repo_root, plan["reload_plan"]
            )
        )
        if not compatibility.get("ok"):
            failures.extend(compatibility.get("failures", []))
        if authenticated_materialization and authenticated_materialization != materialization:
            failures.append("full-compile materialization changed during validation")
        expected_materialization = {
            "schema": quartus_flow.MATERIALIZATION_SCHEMA,
            "flow": "quartus_full_compile",
            "selector": plan["selector"],
            "project": plan["manifest"]["project"],
            "project_dir": _repo_relative(repo_root, source["project_dir"]),
        }
    else:
        compatibility, _ = quartus_flow._base_compile_compatibility(
            repo_root, plan["reload_plan"]
        )
        if not compatibility.get("ok"):
            failures.extend(compatibility.get("failures", []))
        recorded_compatibility = flow_report.get("base_compatibility")
        if not isinstance(recorded_compatibility, dict) or recorded_compatibility.get("ok") is not True:
            failures.append("reload report lacks passing base compatibility")
        else:
            for key in (
                "selector", "report", "materialization_manifest",
                "design_fingerprint", "project_fingerprint",
                "database_sha256", "base_sof_sha256",
            ):
                if recorded_compatibility.get(key) != compatibility.get(key):
                    failures.append(
                        f"reload base compatibility {key} is stale or substituted"
                    )
        memory = flow_report.get("memory_initialization")
        if not isinstance(memory, dict) or memory.get("ok") is not True:
            failures.append("reload report lacks passing memory initialization")
        assembler = flow_report.get("assembler")
        if not isinstance(assembler, dict) or assembler.get("ok") is not True:
            failures.append("reload report lacks passing assembler evidence")
        commands = flow_report.get("commands")
        if not isinstance(commands, dict):
            failures.append("reload report commands must be a mapping")
            commands = {}
        for stage in ("database", "assembler"):
            stage_report = commands.get(stage)
            if (
                not isinstance(stage_report, dict)
                or stage_report.get("ok") is not True
                or stage_report.get("returncode") != 0
                or stage_report.get("timed_out")
                or stage_report.get("cleanup_ok") is False
            ):
                failures.append(
                    f"reload report does not prove a clean {stage} command"
                )
        current_assembler = quartus_flow._assembler_evidence(
            repo_root, plan["reload_plan"]
        )
        if current_assembler.get("ok") is not True:
            failures.append(
                "current reload assembler evidence is invalid: "
                + "; ".join(current_assembler.get("failures", []))
            )
        elif isinstance(assembler, dict):
            for key in (
                "report", "report_sha256", "sof", "sof_sha256",
                "sof_size_bytes",
            ):
                if assembler.get(key) != current_assembler.get(key):
                    failures.append(
                        f"reload assembler {key} is stale or substituted"
                    )
        expected_materialization = {
            "schema": quartus_flow.RELOAD_MATERIALIZATION_SCHEMA,
            "flow": quartus_flow.RELOAD_FLOW,
            "selector": plan["selector"],
            "base_selector": plan["base_selector"],
            "project": plan["manifest"]["project"],
            "project_dir": _repo_relative(repo_root, source["project_dir"]),
        }
        try:
            quartus_flow._verify_reload_materialization(
                repo_root, plan["reload_plan"], materialization
            )
        except (
            OSError, KeyError, TypeError, quartus_flow.QuartusFlowError
        ) as exc:
            failures.append(f"reload materialization is incompatible: {exc}")

    _validate_identity(
        materialization, expected_materialization, "materialization", failures
    )
    if materialization.get("memory_init_bindings") != plan["manifest"]["software_image"]["init_bindings"]:
        failures.append("materialization memory bindings differ from board contract")
    _validate_current_image(
        repo_root, plan["selector"], materialization, image_validator, failures
    )

    artifacts = flow_report.get("artifacts")
    if not isinstance(artifacts, dict):
        failures.append("artifact report artifacts must be a mapping")
        artifacts = {}
    for name, path in source["outputs"].items():
        record = artifacts.get(name)
        expected_artifact_path = _repo_relative(repo_root, path)
        if not isinstance(record, dict):
            failures.append(f"artifact report is missing required output: {name}")
            continue
        if record.get("path") != expected_artifact_path:
            failures.append(f"artifact report path is wrong for required output: {name}")
        if record.get("present") is not True:
            failures.append(f"artifact report does not mark required output present: {name}")
        if not path.is_file():
            failures.append(f"builder-declared artifact is missing: {expected_artifact_path}")
            continue
        try:
            current_artifact_hash = _sha256(path)
        except OSError as exc:
            failures.append(f"unable to hash builder-declared artifact {name}: {exc}")
            continue
        if record.get("sha256") != current_artifact_hash:
            failures.append(f"builder-declared artifact hash mismatch: {name}")

    expected_path = _repo_relative(repo_root, expected_sof)
    sof_hash = None
    sof_size = 0
    if expected_sof.is_file():
        try:
            sof_hash = _sha256(expected_sof)
            sof_size = expected_sof.stat().st_size
        except OSError as exc:
            failures.append(f"unable to read builder-declared SOF: {exc}")
    else:
        failures.append(f"builder-declared SOF is missing: {expected_path}")
    sof_record = artifacts.get(plan["sof_name"])
    if (
        isinstance(sof_record, dict)
        and sof_hash is not None
        and sof_record.get("sha256") != sof_hash
    ):
        failures.append("builder-declared SOF changed during validation")
    if sof_size and sof_size < MIN_SOF_BYTES:
        failures.append(
            f"builder-declared SOF is implausibly truncated ({sof_size} bytes)"
        )

    if plan["artifact_flow"] == "mif_reload" and expected_sof.is_file():
        assembler = flow_report.get("assembler", {})
        memory = flow_report.get("memory_initialization", {})
        if assembler.get("sof") != expected_path:
            failures.append("reload assembler names an unexpected SOF path")
        if assembler.get("sof_sha256") != sof_hash:
            failures.append("reload assembler SOF hash is stale")
        if memory.get("reloaded_sof_sha256") != sof_hash:
            failures.append("reload memory evidence SOF hash is stale")
    try:
        final_artifact_report_sha256 = _sha256(source["report_json"])
        final_materialization_sha256 = _sha256(
            source["materialization_manifest"]
        )
    except OSError as exc:
        failures.append(
            f"artifact provenance changed or became unreadable during validation: {exc}"
        )
        final_artifact_report_sha256 = None
        final_materialization_sha256 = None
    if (
        final_artifact_report_sha256 != initial_artifact_report_sha256
        or final_materialization_sha256 != initial_materialization_sha256
    ):
        failures.append("artifact report or materialization changed during validation")

    return {
        "ok": not failures,
        "failures": failures,
        "sof_sha256": sof_hash,
        "sof_size_bytes": sof_size,
        "artifact_report_sha256": initial_artifact_report_sha256,
        "materialization_manifest_sha256": initial_materialization_sha256,
        "flow_report": flow_report,
        "materialization": materialization,
    }


def _materialize_program_snapshot(
    repo_root: Path,
    plan: dict,
    selected_hash: str,
    artifact_report_sha256: str,
    materialization_sha256: str,
) -> dict:
    snapshot = plan["snapshot"]
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    try:
        with plan["sof"].open("rb") as source, snapshot.open("xb") as destination:
            shutil.copyfileobj(source, destination)
            destination.flush()
            os.fsync(destination.fileno())
        snapshot_hash = _sha256(snapshot)
        source_hash = _sha256(plan["sof"])
        current_report_hash = _sha256(plan["source_plan"]["report_json"])
        current_materialization_hash = _sha256(
            plan["source_plan"]["materialization_manifest"]
        )
        snapshot_size = snapshot.stat().st_size
    except OSError as exc:
        try:
            snapshot.unlink(missing_ok=True)
        except OSError:
            pass
        raise ProgrammingError(
            f"unable to materialize authenticated programming snapshot: {exc}"
        ) from exc
    failures = []
    if snapshot_hash != selected_hash or source_hash != selected_hash:
        failures.append("source SOF changed while creating programming snapshot")
    if current_report_hash != artifact_report_sha256:
        failures.append("artifact report changed while creating programming snapshot")
    if current_materialization_hash != materialization_sha256:
        failures.append(
            "materialization changed while creating programming snapshot"
        )
    if failures:
        try:
            snapshot.unlink(missing_ok=True)
        except OSError:
            pass
        raise ProgrammingError("; ".join(failures))
    return {
        "path": _repo_relative(repo_root, snapshot),
        "present": True,
        "size_bytes": snapshot_size,
        "sha256": snapshot_hash,
        "pre_program_sha256": None,
        "post_program_sha256": None,
    }


def _parse_cables(output: str) -> List[dict]:
    cables = []
    for line in output.splitlines():
        match = _CABLE_RE.match(line)
        if not match:
            continue
        name = match.group(2).strip()
        cables.append({
            "index": int(match.group(1)),
            "name": name,
            "usb_blaster": "usb-blaster" in name.lower(),
        })
    return cables


def _select_cable(cables: List[dict], requested: Optional[str]) -> Tuple[Optional[dict], str]:
    usb = [item for item in cables if item["usb_blaster"]]
    if requested:
        matches = [
            item for item in usb
            if requested == str(item["index"])
            or requested.casefold() == item["name"].casefold()
        ]
        if len(matches) == 1:
            return matches[0], ""
        return None, (
            f"requested USB-Blaster cable '{requested}' was not discovered; "
            "fix -cable selection and retry"
        )
    if len(usb) == 1:
        return usb[0], ""
    if not usb:
        return None, (
            "no USB-Blaster cable was discovered; connect/power the DE10-Lite, "
            "install the cable driver, and retry"
        )
    return None, (
        "multiple USB-Blaster cables were discovered; pass -cable with the exact "
        "reported name or index"
    )


def _markdown(report: dict) -> str:
    sof = report["sof"]
    cable = report["cable"]
    verification = report["verification"]
    lines = [
        "# Safe FPGA Programming Report",
        "",
        f"- Status: `{report['status']}`",
        f"- Selector: `{report['selector']}`",
        f"- Board/project/top: `{report['board']}` / `{report['project']}` / `{report['top']}`",
        f"- Artifact flow: `{report['artifact_flow']}`",
        f"- SOF: `{sof['path']}`",
        f"- Source SOF SHA-256: `{sof.get('sha256')}`",
        f"- Program snapshot: `{report['program_snapshot'].get('path')}`",
        f"- Program snapshot SHA-256: `{report['program_snapshot'].get('sha256')}`",
        f"- Execution lock: `{report.get('execution_lock')}`",
        f"- quartus_pgm: `{report['quartus_pgm'].get('resolved')}`",
        f"- USB-Blaster: `{cable.get('selected')}`",
        f"- Verification: `{verification.get('ok')}`",
        f"- UART sanity: `{report['uart_sanity'].get('status')}` (separate verdict)",
        f"- Reason: {report['reason']}",
        f"- Remediation: {report.get('remediation') or 'none'}",
        "",
    ]
    if report.get("base_selector"):
        lines.insert(4, f"- Fitted base selector: `{report['base_selector']}`")
    if verification.get("failures"):
        lines.extend(["## Verification Failures", ""])
        lines.extend(f"- {item}" for item in verification["failures"])
        lines.append("")
    return "\n".join(lines)


def _write_reports(repo_root: Path, plan: dict, report: dict, log_text: str) -> None:
    plan["reports_dir"].mkdir(parents=True, exist_ok=True)
    plan["log"].write_text(log_text, encoding="utf-8")
    report["log"] = _repo_relative(repo_root, plan["log"])
    report["written"] = (
        [report["program_snapshot"]["path"]]
        if report["program_snapshot"]["present"]
        else []
    ) + [
        report["log"],
        _repo_relative(repo_root, plan["report_json"]),
        _repo_relative(repo_root, plan["report_markdown"]),
    ]
    plan["report_markdown"].write_text(_markdown(report), encoding="utf-8")
    plan["report_json"].write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _run_locked(
    repo_root: Path,
    selector: str,
    image_validator: Callable[[str], dict],
    dry_run: bool = False,
    artifact_flow: str = "auto",
    quartus_pgm: Optional[str] = None,
    cable: Optional[str] = None,
    tool_resolver: Callable[[str], Optional[str]] = shutil.which,
    command_runner: Callable[[List[str], Path, int], dict] = process_runner.run_command,
    base_selector: Optional[str] = None,
) -> dict:
    invalidated = False
    if not dry_run:
        try:
            attempt_root = quartus_flow._flow_root_for_attempt(
                repo_root, selector, quartus_flow.PROGRAM_FLOW
            )
            invalidated = quartus_flow._invalidate_previous_output(
                repo_root, {"flow_root": attempt_root}
            )
        except (OSError, quartus_flow.QuartusFlowError) as exc:
            return {
                "schema": PROGRAM_SCHEMA,
                "target": quartus_flow.PROGRAM_FLOW,
                "selector": selector,
                "dry_run": False,
                "ok": False,
                "status": "failed",
                "reason": f"unable to invalidate prior programming evidence: {exc}",
                "remediation": "Fix the generated-root path/link state, then retry.",
                "written": [],
            }
    try:
        plan = build_plan(
            repo_root, selector, artifact_flow, quartus_pgm=quartus_pgm,
            cable=cable, base_selector=base_selector
        )
    except (OSError, ProgrammingError, quartus_flow.QuartusFlowError) as exc:
        return {
            "schema": PROGRAM_SCHEMA,
            "target": quartus_flow.PROGRAM_FLOW,
            "selector": selector,
            "dry_run": dry_run,
            "ok": False,
            "status": "failed",
            "reason": str(exc),
            "remediation": "Fix the DE10-Lite target/project/top/selector contract, then retry.",
            "invalidated_previous_output": invalidated,
            "written": [],
        }
    report = _base_report(repo_root, plan, dry_run)
    report["invalidated_previous_output"] = invalidated
    if dry_run:
        report.update(
            ok=True,
            status="planned",
            reason=(
                "dry-run validated the DE10-Lite identity, selector, builder-only "
                "SOF path, programming report paths, and command contract"
            ),
            remediation="Run without -dry_run on runner:self-hosted after a valid full compile or MIF reload.",
        )
        return report

    artifact = _validate_artifact(repo_root, plan, image_validator)
    verification = report["verification"]
    verification["failures"].extend(artifact["failures"])
    if not artifact["ok"]:
        action = "reload MIFs" if plan["artifact_flow"] == "mif_reload" else "rebuild"
        _fail(
            report,
            "builder-declared SOF validation failed: " + "; ".join(artifact["failures"]),
            (
                f"{action} for selector '{selector}' through frog-build, or fix the "
                "target selection; never pass an ad-hoc SOF."
            ),
        )
        _write_reports(
            repo_root, plan, report, "[safe_program artifact validation]\n" + report["reason"]
        )
        return report
    selected_hash = artifact["sof_sha256"]
    report["artifact_report_sha256"] = artifact["artifact_report_sha256"]
    report["materialization_manifest_sha256"] = artifact[
        "materialization_manifest_sha256"
    ]
    report["sof"].update(
        present=True,
        size_bytes=artifact["sof_size_bytes"],
        sha256=selected_hash,
    )
    verification.update(
        artifact_contract=True,
        sof_path_is_builder_declared=True,
        sof_hash_matches_contract=True,
    )

    resolved, resolution = _resolve_tool(
        repo_root, plan["requested_tool"], tool_resolver
    )
    report["quartus_pgm"]["resolution"] = resolution
    if not resolved:
        _fail(
            report,
            resolution,
            "Install/fix quartus_pgm on runner:self-hosted or pass its absolute/repo-relative path; use -dry_run for portable validation.",
        )
        _write_reports(
            repo_root, plan, report, "[safe_program tool resolution]\n" + report["reason"]
        )
        return report
    report["quartus_pgm"]["resolved"] = resolved

    try:
        snapshot = _materialize_program_snapshot(
            repo_root,
            plan,
            selected_hash,
            report["artifact_report_sha256"],
            report["materialization_manifest_sha256"],
        )
    except ProgrammingError as exc:
        verification["failures"].append(str(exc))
        _fail(
            report,
            "authenticated programming snapshot failed: " + str(exc),
            "Rerun the matching full compile or MIF reload, then retry programming.",
        )
        _write_reports(
            repo_root, plan, report, "[safe_program snapshot]\n" + report["reason"]
        )
        return report
    report["program_snapshot"].update(snapshot)
    verification["program_snapshot_matches_authenticated_sof"] = True

    discovery_command = [resolved, "-l"]
    report["commands"]["discovery"] = discovery_command
    discovery = command_runner(
        discovery_command, repo_root, DISCOVERY_TIMEOUT_SECONDS
    )
    discovery_output = discovery.get("output") or ""
    report["discovery"].update(
        attempted=True,
        returncode=discovery.get("returncode"),
        timed_out=bool(discovery.get("timed_out")),
        cleanup_ok=discovery.get("cleanup_ok"),
        output_tail="\n".join(discovery_output.strip().splitlines()[-30:]),
    )
    discovered = _parse_cables(discovery_output)
    report["cable"]["discovered"] = discovered
    selected_cable, cable_error = _select_cable(discovered, plan["requested_cable"])
    discovery_ok = (
        bool(discovery.get("ok"))
        and discovery.get("returncode") == 0
        and not discovery.get("timed_out")
        and discovery.get("cleanup_ok") is not False
    )
    if not discovery_ok or selected_cable is None:
        if discovery.get("timed_out"):
            reason = (
                f"quartus_pgm cable discovery timed out after "
                f"{DISCOVERY_TIMEOUT_SECONDS} seconds"
            )
        elif discovery.get("cleanup_ok") is False:
            reason = "quartus_pgm cable-discovery process cleanup failed"
        elif not discovery.get("ok") or discovery.get("returncode") != 0:
            reason = (
                "quartus_pgm cable discovery failed with return code "
                f"{discovery.get('returncode')}"
            )
        else:
            reason = cable_error
        _fail(
            report,
            reason,
            "Connect/power the DE10-Lite, fix the USB-Blaster driver or -cable selection, then retry.",
        )
        _write_reports(
            repo_root, plan, report,
            "[quartus_pgm -l]\n" + discovery_output
        )
        return report
    report["cable"].update(
        selected=selected_cable["name"], index=selected_cable["index"]
    )
    verification["usb_blaster_discovered"] = True

    try:
        current_hash = _sha256(plan["sof"]) if plan["sof"].is_file() else None
        current_snapshot_hash = (
            _sha256(plan["snapshot"]) if plan["snapshot"].is_file() else None
        )
    except OSError as exc:
        current_hash = None
        current_snapshot_hash = None
        verification["failures"].append(
            f"selected SOF or programming snapshot became unreadable before programming: {exc}"
        )
    try:
        current_artifact_report_hash = _sha256(plan["source_plan"]["report_json"])
        current_materialization_hash = _sha256(
            plan["source_plan"]["materialization_manifest"]
        )
    except OSError as exc:
        current_artifact_report_hash = None
        current_materialization_hash = None
        verification["failures"].append(
            f"artifact provenance became unreadable before programming: {exc}"
        )
    verification["provenance_unchanged_before_programming"] = (
        current_artifact_report_hash == report["artifact_report_sha256"]
        and current_materialization_hash
        == report["materialization_manifest_sha256"]
    )
    if not verification["provenance_unchanged_before_programming"]:
        verification["failures"].append(
            "artifact report or materialization changed before programming"
        )
    if current_hash != selected_hash:
        verification["failures"].append(
            "selected SOF changed after cable discovery and before programming"
        )
    if current_snapshot_hash != selected_hash:
        verification["failures"].append(
            "authenticated programming snapshot changed before programming"
        )
    report["sof"]["pre_program_sha256"] = current_hash
    report["program_snapshot"]["pre_program_sha256"] = current_snapshot_hash
    if (
        current_hash != selected_hash
        or current_snapshot_hash != selected_hash
        or not verification["provenance_unchanged_before_programming"]
    ):
        _fail(
            report,
            "; ".join(verification["failures"]),
            "Rerun the matching full compile or MIF reload, then retry programming.",
        )
        _write_reports(
            repo_root, plan, report,
            "[quartus_pgm -l]\n" + discovery_output
        )
        return report

    program_command = [
        resolved,
        "-c", str(selected_cable["index"]),
        "-m", "JTAG",
        "-o", f"p;{plan['snapshot'].resolve()}",
    ]
    report["commands"]["program"] = program_command
    result = command_runner(program_command, repo_root, PROGRAM_TIMEOUT_SECONDS)
    output = result.get("output") or ""
    report["programming"].update(
        attempted=True,
        returncode=result.get("returncode"),
        timed_out=bool(result.get("timed_out")),
        cleanup_ok=result.get("cleanup_ok"),
        output_tail="\n".join(output.strip().splitlines()[-30:]),
    )
    try:
        post_hash = _sha256(plan["snapshot"]) if plan["snapshot"].is_file() else None
        source_post_hash = _sha256(plan["sof"]) if plan["sof"].is_file() else None
    except OSError as exc:
        post_hash = None
        source_post_hash = None
        verification["failures"].append(
            f"programming snapshot became unreadable during programming: {exc}"
        )
    report["sof"]["post_program_sha256"] = source_post_hash
    report["program_snapshot"]["post_program_sha256"] = post_hash
    verification["source_sof_unchanged_during_programming"] = (
        current_hash == selected_hash == source_post_hash
    )
    verification["program_snapshot_unchanged_during_programming"] = (
        current_snapshot_hash == selected_hash == post_hash
    )
    verification["quartus_success_banner"] = bool(_SUCCESS_BANNER_RE.search(output))
    verification["progress_100_percent"] = bool(_SUCCESS_PROGRESS_RE.search(output))
    verification["configuration_succeeded"] = bool(_SUCCESS_CONFIGURED_RE.search(output))
    verification["operations_succeeded"] = bool(_SUCCESS_OPERATIONS_RE.search(output))
    verification["configuration_success_evidence"] = (
        verification["progress_100_percent"]
        or (
            verification["configuration_succeeded"]
            and verification["operations_succeeded"]
        )
    )
    verification["no_error_signature"] = not bool(_ERROR_RE.search(output))
    program_ok = (
        bool(result.get("ok"))
        and result.get("returncode") == 0
        and not result.get("timed_out")
        and result.get("cleanup_ok") is not False
        and verification["program_snapshot_unchanged_during_programming"]
        and verification["quartus_success_banner"]
        and verification["configuration_success_evidence"]
        and verification["no_error_signature"]
    )
    if not verification["program_snapshot_unchanged_during_programming"]:
        verification["failures"].append(
            "authenticated programming snapshot changed during programming"
        )
    if not verification["quartus_success_banner"]:
        verification["failures"].append(
            "quartus_pgm output lacks the Programmer success banner"
        )
    if not verification["configuration_success_evidence"]:
        verification["failures"].append(
            "quartus_pgm output lacks affirmative configuration-success evidence"
        )
    if not verification["no_error_signature"]:
        verification["failures"].append(
            "quartus_pgm output contains an error/failure signature"
        )
    if not bool(result.get("ok")) or result.get("returncode") != 0:
        verification["failures"].append(
            f"quartus_pgm failed with return code {result.get('returncode')}"
        )
    if result.get("timed_out"):
        verification["failures"].append(
            f"quartus_pgm timed out after {PROGRAM_TIMEOUT_SECONDS} seconds"
        )
    if result.get("cleanup_ok") is False:
        verification["failures"].append(
            "quartus_pgm process-tree cleanup failed or could not be verified"
        )
    verification["ok"] = program_ok
    if program_ok:
        report.update(
            ok=True,
            status="success",
            reason=(
                "USB-Blaster JTAG programming completed with authenticated SOF "
                "and strict Quartus verification evidence"
            ),
            remediation="none",
        )
    else:
        _fail(
            report,
            "Quartus programming did not produce complete success evidence: "
            + "; ".join(verification["failures"]),
            "Check USB-Blaster/JTAG power and cable state; rebuild/reload only if the SOF evidence failed. UART is a separate post-program check.",
        )
    _write_reports(
        repo_root,
        plan,
        report,
        "[quartus_pgm -l]\n" + discovery_output + "\n\n[quartus_pgm program]\n" + output,
    )
    return report


def run(
    repo_root: Path,
    selector: str,
    image_validator: Callable[[str], dict],
    dry_run: bool = False,
    artifact_flow: str = "auto",
    quartus_pgm: Optional[str] = None,
    cable: Optional[str] = None,
    tool_resolver: Callable[[str], Optional[str]] = shutil.which,
    command_runner: Callable[[List[str], Path, int], dict] = process_runner.run_command,
    base_selector: Optional[str] = None,
) -> dict:
    if dry_run:
        return _run_locked(
            repo_root,
            selector,
            image_validator,
            dry_run=True,
            artifact_flow=artifact_flow,
            quartus_pgm=quartus_pgm,
            cable=cable,
            tool_resolver=tool_resolver,
            command_runner=command_runner,
            base_selector=base_selector,
        )
    try:
        lock_path = _acquire_program_lock(repo_root, selector)
    except (OSError, ProgrammingError, quartus_flow.QuartusFlowError) as exc:
        return {
            "schema": PROGRAM_SCHEMA,
            "target": quartus_flow.PROGRAM_FLOW,
            "selector": selector,
            "dry_run": False,
            "ok": False,
            "status": "failed",
            "reason": f"unable to acquire exclusive programming lock: {exc}",
            "remediation": (
                "Wait for the active attempt, or remove the generated lock only "
                "after proving its owning process is gone."
            ),
            "invalidated_previous_output": False,
            "written": [],
        }
    try:
        return _run_locked(
            repo_root,
            selector,
            image_validator,
            dry_run=False,
            artifact_flow=artifact_flow,
            quartus_pgm=quartus_pgm,
            cable=cable,
            tool_resolver=tool_resolver,
            command_runner=command_runner,
            base_selector=base_selector,
        )
    finally:
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass
