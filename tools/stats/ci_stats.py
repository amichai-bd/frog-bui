#!/usr/bin/env python3
"""Normalize builder JSON reports into reviewer-facing CI statistics."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


SCHEMA = "frog.ci_stats.v1"
CONFIG_SCHEMA = "frog.ci_stats_config.v1"


def _repo_path(repo_root: Path, value: str, field: str) -> Path:
    relative = Path(value)
    if relative.is_absolute():
        raise ValueError(f"{field} must be repository-relative")
    resolved = (repo_root / relative).resolve()
    if resolved != repo_root.resolve() and repo_root.resolve() not in resolved.parents:
        raise ValueError(f"{field} must stay inside the repository")
    return resolved


def _test_counts(payload: dict) -> dict[str, int]:
    counts = {
        "total": 0, "passed": 0, "validated": 0, "failed": 0,
        "planned": 0, "skipped": 0,
    }
    tests = payload.get("tests", [])
    if not isinstance(tests, list):
        return counts
    for test in tests:
        if not isinstance(test, dict):
            continue
        counts["total"] += 1
        result = str(test.get("result", "")).lower()
        if result == "planned":
            counts["planned"] += 1
        elif result == "validated":
            counts["validated"] += 1
        elif result in {"skipped", "not-run"}:
            counts["skipped"] += 1
        elif test.get("ok") is True:
            counts["passed"] += 1
        else:
            counts["failed"] += 1
    return counts


def _load_report(repo_root: Path, entry: dict, dry_run: bool) -> dict:
    required_fields = {
        "label", "category", "command", "runner", "required", "mode",
        "input", "expected_outputs", "log_paths", "failure_triage",
    }
    missing = sorted(required_fields - set(entry))
    if missing:
        raise ValueError(
            f"statistics report entry is missing fields {', '.join(missing)}"
        )
    if entry["category"] not in {"compile", "test", "regression"}:
        raise ValueError(f"unsupported statistics category: {entry['category']}")
    if entry["runner"] not in {"hosted", "self-hosted"}:
        raise ValueError(f"unsupported statistics runner: {entry['runner']}")
    if entry["mode"] not in {"executed", "dry-run-contract"}:
        raise ValueError(f"unsupported statistics mode: {entry['mode']}")
    if not isinstance(entry["required"], bool):
        raise ValueError("statistics required field must be boolean")
    if not isinstance(entry["log_paths"], list) or not all(
        isinstance(path, str) for path in entry["log_paths"]
    ):
        raise ValueError("statistics log_paths must be a list of strings")
    if not isinstance(entry["expected_outputs"], list) or not all(
        isinstance(path, str) for path in entry["expected_outputs"]
    ):
        raise ValueError("statistics expected_outputs must be a list of strings")
    input_path = _repo_path(repo_root, entry["input"], "report input")
    item = {
        key: entry[key]
        for key in (
            "label", "category", "command", "runner", "required", "mode",
            "expected_outputs", "log_paths", "failure_triage",
        )
    }
    if "producer_runner" in entry:
        item["producer_runner"] = entry["producer_runner"]
    item["report_path"] = entry["input"]
    item["test_counts"] = {
        "total": 0, "passed": 0, "validated": 0, "failed": 0,
        "planned": 0, "skipped": 0,
    }

    if dry_run:
        item.update({"status": "planned", "ok": True, "diagnostic": "dry-run"})
        return item
    if not input_path.is_file():
        item.update({
            "status": "missing",
            "ok": not entry["required"],
            "diagnostic": f"report input is missing: {entry['input']}",
        })
        return item
    try:
        payload = json.loads(input_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        item.update({"status": "invalid", "ok": False, "diagnostic": str(exc)})
        return item
    if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
        item.update({
            "status": "invalid", "ok": False,
            "diagnostic": "report must be a JSON object with a boolean ok field",
        })
        return item
    if entry["mode"] == "executed" and payload.get("dry_run") is True:
        item.update({
            "status": "invalid", "ok": False,
            "diagnostic": "executed report cannot use a dry-run payload",
        })
        return item
    if entry["mode"] == "dry-run-contract" and payload.get("dry_run") is not True:
        item.update({
            "status": "invalid", "ok": False,
            "diagnostic": "dry-run-contract report must use a dry-run payload",
        })
        return item
    payload_result = str(payload.get("result", payload.get("status", ""))).lower()
    if payload_result in {"skipped", "not-run"}:
        item.update({
            "status": "skipped", "ok": not entry["required"],
            "diagnostic": f"required report was not executed: {payload_result}",
        })
        return item
    missing_outputs = [
        output for output in entry["expected_outputs"]
        if not _repo_path(repo_root, output, "expected output").exists()
    ]
    if missing_outputs:
        item.update({
            "status": "missing-output", "ok": False,
            "diagnostic": "expected output is missing: " + ", ".join(missing_outputs),
        })
        return item
    item["test_counts"] = _test_counts(payload)
    item.update({
        "status": "pass" if payload["ok"] else "fail",
        "ok": payload["ok"],
        "diagnostic": payload.get("error") or payload.get("reason") or "",
    })
    return item


def _summary(items: list[dict]) -> dict[str, int]:
    summary = {
        "reports_total": len(items), "reports_passed": 0, "reports_failed": 0,
        "reports_missing": 0, "reports_planned": 0, "reports_skipped": 0,
        "tests_total": 0, "tests_passed": 0, "tests_validated": 0,
        "tests_failed": 0, "tests_planned": 0, "tests_skipped": 0,
    }
    for item in items:
        status = item["status"]
        if status == "pass":
            summary["reports_passed"] += 1
        elif status == "planned":
            summary["reports_planned"] += 1
        elif status.startswith("missing"):
            summary["reports_missing"] += 1
        elif status == "skipped":
            summary["reports_skipped"] += 1
        else:
            summary["reports_failed"] += 1
        counts = item["test_counts"]
        for field in ("total", "passed", "validated", "failed", "planned", "skipped"):
            summary[f"tests_{field}"] += counts[field]
    return summary


def _category_summary(items: list[dict]) -> dict[str, dict[str, int]]:
    categories: dict[str, dict[str, int]] = {}
    for item in items:
        counts = categories.setdefault(
            item["category"],
            {
                "total": 0, "passed": 0, "failed": 0, "missing": 0,
                "planned": 0, "skipped": 0,
            },
        )
        counts["total"] += 1
        status = item["status"]
        if status == "pass":
            counts["passed"] += 1
        elif status == "planned":
            counts["planned"] += 1
        elif status.startswith("missing"):
            counts["missing"] += 1
        elif status == "skipped":
            counts["skipped"] += 1
        else:
            counts["failed"] += 1
    return categories


def render_markdown(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "# FROG CI Statistics", "",
        f"Overall status: **{'PASS' if report['ok'] else 'FAIL'}**", "",
        "| Reports | Passed | Failed | Missing | Planned | Skipped |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
        (
            f"| {summary['reports_total']} | {summary['reports_passed']} | "
            f"{summary['reports_failed']} | {summary['reports_missing']} | "
            f"{summary['reports_planned']} | {summary['reports_skipped']} |"
        ), "",
        "## Categories", "",
        "| Category | Total | Passed | Failed | Missing | Planned | Skipped |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for category, counts in sorted(report["categories"].items()):
        lines.append(
            f"| {category} | {counts['total']} | {counts['passed']} | "
            f"{counts['failed']} | {counts['missing']} | {counts['planned']} | "
            f"{counts['skipped']} |"
        )
    lines.extend([
        "",
        "| Tests | Passed | Validated | Failed | Planned | Skipped |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
        (
            f"| {summary['tests_total']} | {summary['tests_passed']} | "
            f"{summary['tests_validated']} | {summary['tests_failed']} | "
            f"{summary['tests_planned']} | {summary['tests_skipped']} |"
        ), "", "## Reports", "",
        "| Label | Category | Status | Owning runner | Mode | Report/log paths |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for item in report["reports"]:
        paths = ", ".join(dict.fromkeys([item["report_path"], *item["log_paths"]]))
        lines.append(
            f"| {item['label']} | {item['category']} | {item['status']} | "
            f"{item['runner']} | {item['mode']} | {paths} |"
        )
    failed_items = [item for item in report["reports"] if not item["ok"]]
    if failed_items:
        lines.extend(["", "## Failure triage", ""])
        for item in failed_items:
            lines.extend([
                f"- **{item['label']} diagnostic:** {item['diagnostic']}",
                f"- **Triage:** {item['failure_triage']}",
            ])
    lines.extend(["", "## Commands", ""])
    lines.extend(f"- `{item['command']}`" for item in report["reports"])
    return "\n".join(lines) + "\n"


def collect(
    repo_root: Path,
    config_path: Path,
    output_override: Optional[Path] = None,
    dry_run: bool = False,
) -> dict:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if config.get("schema") != CONFIG_SCHEMA:
        raise ValueError(f"statistics config must use {CONFIG_SCHEMA}")
    reports = config.get("reports")
    if not isinstance(reports, list) or not reports:
        raise ValueError("statistics config must define a non-empty reports list")
    configured_output = output_override or Path(config.get("output_root", ""))
    output_root = _repo_path(repo_root, configured_output.as_posix(), "output root")
    workdir = (repo_root / "workdir").resolve()
    if output_root != workdir and workdir not in output_root.parents:
        raise ValueError("statistics output root must stay under workdir/")

    items = [_load_report(repo_root, entry, dry_run) for entry in reports]
    report = {
        "schema": SCHEMA,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "ci": {
            "workflow": os.environ.get("GITHUB_WORKFLOW", "local"),
            "run_id": os.environ.get("GITHUB_RUN_ID", "local"),
            "job": os.environ.get("GITHUB_JOB", "local"),
            "revision": os.environ.get("GITHUB_SHA", "local"),
        },
        "retention_days": config.get("retention_days"),
        "output_root": output_root.relative_to(repo_root).as_posix(),
        "reports": items,
        "summary": _summary(items),
        "categories": _category_summary(items),
        "dry_run": dry_run,
    }
    report["ok"] = all(item["ok"] for item in items)
    report["written"] = []
    if not dry_run:
        output_root.mkdir(parents=True, exist_ok=True)
        json_path = output_root / "ci-stats.json"
        markdown_path = output_root / "ci-stats.md"
        report["written"] = [
            json_path.relative_to(repo_root).as_posix(),
            markdown_path.relative_to(repo_root).as_posix(),
        ]
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return report
