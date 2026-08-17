"""Shared-schema loader for focused RV32I conformance programs."""

from __future__ import annotations

import json
import re
from pathlib import Path


SUITE_PATH = Path("src/dv/rv_cpu/tests/rv32i_conformance/suite.json")
SUITE_SCHEMA = "frog.dv_rv32i_conformance_suite.v1"
TEST_SCHEMA = "frog.dv_rv32i_conformance_test.v1"
LEVELS = ("level0", "level1", "level2")
SHARED_KEYS = {
    "architecture",
    "abi",
    "entry",
    "support_source",
    "linker_script",
    "memory_map",
    "testbench",
    "top",
    "retire_model",
    "memory_regions",
    "artifact_suffixes",
}
TEST_REQUIRED_KEYS = {
    "schema",
    "id",
    "source",
    "category",
    "tags",
    "checks",
    "regression_level",
    "timeout_cycles",
    "expected_signature",
    "expected_traps",
    "oracle",
}
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SHARED_STRING_KEYS = (
    "architecture",
    "abi",
    "entry",
    "support_source",
    "linker_script",
    "memory_map",
    "testbench",
    "top",
    "retire_model",
)
EXPECTED_MEMORY_REGIONS = {
    "imem": {"section": ".text"},
    "dmem": {"section": ".data"},
    "vga_text": {"section": ".vga_text"},
    "vga_font": {"section": ".vga_font"},
}
EXPECTED_ARTIFACT_SUFFIXES = {
    "elf": "elf",
    "map": "map",
    "size": "size",
    "symbols": "symbols",
    "disassembly": "disassembly",
    "bin": "bin",
    "hex": "hex",
    "imem_bin": "imem.bin",
    "dmem_bin": "dmem.bin",
    "vga_text_bin": "vga_text.bin",
    "vga_font_bin": "vga_font.bin",
    "imem_mif": "imem.mif",
    "dmem_mif": "dmem.mif",
    "vga_text_mif": "vga_text.mif",
    "vga_font_mif": "vga_font.mif",
    "image_manifest": "image.json",
}


def _read_json(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return payload


def _require_repo_file(repo_root: Path, relative_path: str, label: str) -> None:
    path = Path(relative_path)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"{label} must be a repository-relative path: {relative_path}")
    if not (repo_root / path).is_file():
        raise ValueError(f"{label} does not exist: {relative_path}")

def validate_shared_defaults(repo_root: Path, shared: dict) -> None:
    missing = sorted(SHARED_KEYS - set(shared))
    if missing:
        raise ValueError(
            "conformance suite shared defaults are missing: " + ", ".join(missing)
        )
    for field in SHARED_STRING_KEYS:
        if not isinstance(shared[field], str) or not shared[field]:
            raise ValueError(f"conformance suite shared {field} must be a non-empty string")
    if shared["architecture"] != "rv32i_zicsr_zifencei":
        raise ValueError("conformance suite architecture must be rv32i_zicsr_zifencei")
    if shared["abi"] != "ilp32":
        raise ValueError("conformance suite ABI must be ilp32")
    if shared["entry"] != "_start":
        raise ValueError("conformance suite entry must be _start")
    if shared["top"] != "tb_rv32i_conformance":
        raise ValueError("conformance suite top must be tb_rv32i_conformance")
    if shared["retire_model"] != "independent-rv32i-commit":
        raise ValueError("conformance suite must use independent-rv32i-commit")
    if shared["memory_regions"] != EXPECTED_MEMORY_REGIONS:
        raise ValueError(
            "conformance suite memory_regions must match the software-image section contract"
        )
    if shared["artifact_suffixes"] != EXPECTED_ARTIFACT_SUFFIXES:
        raise ValueError(
            "conformance suite artifact_suffixes must match the complete software-image contract"
        )
    for field in ("support_source", "linker_script", "memory_map", "testbench"):
        _require_repo_file(repo_root, shared[field], f"shared {field}")



def signature_value(test: dict) -> int:
    value = test.get("expected_signature")
    if not isinstance(value, str):
        raise ValueError(f"test {test.get('id')} expected_signature must be a hex string")
    try:
        parsed = int(value, 0)
    except ValueError as exc:
        raise ValueError(
            f"test {test.get('id')} expected_signature is not an integer: {value}"
        ) from exc
    if parsed < 0 or parsed > 0xFFFFFFFF:
        raise ValueError(f"test {test.get('id')} expected_signature exceeds 32 bits")
    return parsed


def validate_test_descriptor(repo_root: Path, descriptor_path: str, test: dict) -> None:
    missing = sorted(TEST_REQUIRED_KEYS - set(test))
    if missing:
        raise ValueError(
            f"conformance descriptor {descriptor_path} is missing: {', '.join(missing)}"
        )
    duplicated = sorted(SHARED_KEYS.intersection(test))
    if duplicated:
        raise ValueError(
            f"conformance descriptor {descriptor_path} duplicates shared defaults: "
            + ", ".join(duplicated)
        )
    if test["schema"] != TEST_SCHEMA:
        raise ValueError(f"conformance descriptor {descriptor_path} must use {TEST_SCHEMA}")
    if not isinstance(test["id"], str) or not ID_RE.fullmatch(test["id"]):
        raise ValueError(f"conformance descriptor has invalid id: {test.get('id')}")
    if test["regression_level"] not in LEVELS:
        raise ValueError(
            f"test {test['id']} regression_level must be one of {', '.join(LEVELS)}"
        )
    if not isinstance(test["timeout_cycles"], int) or test["timeout_cycles"] <= 0:
        raise ValueError(f"test {test['id']} timeout_cycles must be positive")
    if not isinstance(test["expected_traps"], int) or test["expected_traps"] < 0:
        raise ValueError(f"test {test['id']} expected_traps must be non-negative")
    for field in ("tags", "checks"):
        if not isinstance(test[field], list) or not test[field] or not all(
            isinstance(item, str) and item for item in test[field]
        ):
            raise ValueError(f"test {test['id']} {field} must be a non-empty string list")
    if not isinstance(test["category"], str) or not test["category"]:
        raise ValueError(f"test {test['id']} category must be non-empty")
    if not isinstance(test["oracle"], str) or "retire-reference-model" not in test["oracle"]:
        raise ValueError(f"test {test['id']} must declare the retire reference model")
    expected_source = (Path(descriptor_path).parent / "program.S").as_posix()
    if test["source"] != expected_source:
        raise ValueError(
            f"test {test['id']} source must be its self-contained program: "
            f"{expected_source}"
        )
    _require_repo_file(repo_root, test["source"], f"test {test['id']} source")
    signature_value(test)


def load_suite(repo_root: Path) -> dict:
    suite_path = repo_root / SUITE_PATH
    suite = _read_json(suite_path)
    if suite.get("schema") != SUITE_SCHEMA:
        raise ValueError(f"{SUITE_PATH.as_posix()} must use {SUITE_SCHEMA}")
    shared = suite.get("shared")
    if not isinstance(shared, dict):
        raise ValueError("conformance suite must define a shared object")
    validate_shared_defaults(repo_root, shared)

    descriptor_paths = suite.get("tests")
    if not isinstance(descriptor_paths, list) or not descriptor_paths:
        raise ValueError("conformance suite tests must be a non-empty list")
    tests = []
    ids = set()
    suite_dir = SUITE_PATH.parent
    for descriptor_relative in descriptor_paths:
        if not isinstance(descriptor_relative, str):
            raise ValueError("conformance suite test entries must be relative paths")
        descriptor_path = (suite_dir / descriptor_relative).as_posix()
        _require_repo_file(repo_root, descriptor_path, "conformance descriptor")
        test = _read_json(repo_root / descriptor_path)
        validate_test_descriptor(repo_root, descriptor_path, test)
        if test["id"] in ids:
            raise ValueError(f"duplicate conformance test id: {test['id']}")
        if Path(descriptor_relative).parent.name != test["id"]:
            raise ValueError(
                f"test id {test['id']} must match descriptor directory {descriptor_relative}"
            )
        ids.add(test["id"])
        test = dict(test)
        test["descriptor"] = descriptor_path
        tests.append(test)
    return {"path": SUITE_PATH.as_posix(), "shared": shared, "tests": tests}


def select_tests(suite: dict, level: str = "all", test_id: str | None = None) -> list[dict]:
    if level not in (*LEVELS, "all"):
        raise ValueError("supported conformance levels: level0, level1, level2, all")
    selected = [
        test for test in suite["tests"]
        if level == "all" or test["regression_level"] == level
    ]
    if test_id is not None:
        selected = [test for test in selected if test["id"] == test_id]
        if not selected:
            raise ValueError(f"conformance test '{test_id}' is not selected by level '{level}'")
    return selected


def selector(test: dict) -> str:
    return f"rv32i-conformance-{test['id']}"


def manifest_for(test: dict, shared: dict) -> dict:
    selected = selector(test)
    return {
        "schema": "frog.software_image.v1",
        "selector": selected,
        "description": f"Focused RV32I conformance program: {test['id']}",
        "entry": shared["entry"],
        "architecture": shared["architecture"],
        "abi": shared["abi"],
        "sources": [test["source"], shared["support_source"]],
        "linker_script": shared["linker_script"],
        "memory_map": shared["memory_map"],
        "memory_regions": shared["memory_regions"],
        "expected_signature": {
            "symbol": "frog_test_signature",
            "region": "dmem",
            "offset": "0x0",
            "value": test["expected_signature"],
        },
        "artifact_suffixes": shared["artifact_suffixes"],
        "output_root": f"workdir/build/software_images/{selected}",
    }


def materialize_manifest(repo_root: Path, test: dict, shared: dict) -> Path:
    output = repo_root / "workdir" / "build" / "rv32i_conformance" / "manifests"
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{selector(test)}.manifest.json"
    path.write_text(json.dumps(manifest_for(test, shared), indent=2) + "\n", encoding="utf-8")
    return path
